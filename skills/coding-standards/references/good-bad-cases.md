# Go 正反例

每组只比较一个取舍。代码是独立的局部片段，省略包声明、导入和无关类型。先看前提，再判断是否适合当前项目。例子里的业务约定不自动适用于其他系统。

| 想解决的问题 | 看哪组 |
| --- | --- |
| 函数太碎、调用者知道太多、接口过大 | 1–2 |
| 强行复用、状态隐蔽、补丁越积越多 | 3–5 |
| 过度校验、吞错、逐条查询 | 6–8 |
| 并发写入、测试失真 | 9–10 |

## 1. 主流程要让人看懂业务

订单取消需要检查权限和状态，再把取消结果与退款任务一起保存。

**反例**　读者必须进入每个函数才能知道谁查订单、谁改状态、谁提交事务。

```go
func (s *Service) Cancel(ctx context.Context, req Request) error {
	p := newPipeline(req)
	if err := s.prepare(ctx, p); err != nil {
		return err
	}
	if err := s.process(ctx, p); err != nil {
		return err
	}
	return s.finish(ctx, p)
}
```

**正例**　服务表达执行顺序。订单掌握取消规则，存储层负责原子写入。

```go
func (s *Service) Cancel(ctx context.Context, actor Actor, id int64) error {
	order, err := s.orders.Get(ctx, id)
	if err != nil {
		return err
	}
	if err := order.CheckCancelable(actor); err != nil {
		return err
	}

	refund := order.RefundAmount()
	return s.orders.CancelAndQueueRefund(ctx, id, order.Version, refund)
}
```

这里假设 `actor` 来自可信上下文。订单变化会更新版本，存储层按版本和可取消状态做条件更新，成功后才在同一事务创建退款任务。失败要一起回滚。换成一个更短的函数名，无法替代这个保证。

**验证**　读取后若订单已发货，取消失败且没有退款任务。退款任务写入失败时，订单仍保持原状态。

## 2. 按使用者的需要定义接口

结算服务只需要查询汇率。汇率客户端还支持刷新、统计和关闭连接。

**反例**　为了写一个替身，结算服务复制了完整客户端接口。

```go
type RateClient interface {
	Rate(context.Context, string, string) (Rate, error)
	Refresh(context.Context) error
	Stats() Stats
	Close() error
}
```

**正例**　确有替换需求时，在结算包中只描述实际调用的能力。

```go
type rateSource interface {
	Rate(ctx context.Context, from, to string) (Rate, error)
}

type Settlement struct {
	rates rateSource
}
```

客户端可以直接满足这个接口，连接生命周期仍由创建者管理。如果具体类型已经够用，直接使用它即可。若调用方必须保证多个操作原子生效，优先暴露一个完整操作，避免把事务步骤拆成一串小接口。

**验证**　客户端新增管理方法时，结算代码和它的测试替身都无需修改。

## 3. 相似的计算未必属于同一条规则

运费优惠按实付金额判断，会员积分按商品金额判断。两者恰好同时以 100 元为门槛，输入单位为分。

**反例**　两项政策共享一个常量，函数靠布尔参数选择业务含义。

```go
const threshold = 10_000

func eligible(o Order, forShipping bool) bool {
	if forShipping {
		return o.PaidCents >= threshold
	}
	return o.GoodsCents >= threshold
}
```

**正例**　让两项可以独立调整的政策分别命名和演进。

```go
func freeShipping(o Order) bool {
	const minPaidCents = 10_000
	return o.PaidCents >= minPaidCents
}

func earnsPoints(o Order) bool {
	const minGoodsCents = 10_000
	return o.GoodsCents >= minGoodsCents
}
```

两个短函数各自回答一个完整的业务问题。若两项权益确实由同一会员规则统一决定，就共享那条规则。

**验证**　商品金额 120 元、实付 90 元时，只获得积分。运费门槛变化不应改变积分结果。

## 4. 让副作用出现在负责它的入口

读取资料不能续期。只有用户明确续订时才写入新到期时间。

**反例**　普通查询触发续订，调用方还看不到写入失败。

```go
func (s *Service) GetPlan(ctx context.Context, id int64) (Plan, error) {
	plan, err := s.repo.Get(ctx, id)
	if err == nil {
		_ = s.repo.Renew(ctx, id, plan.Version)
	}
	return plan, err
}
```

**正例**　查询入口直接复用现有读取能力。续订入口显式完成授权和写入。

```go
func (s *Service) Renew(ctx context.Context, actor Actor, id int64) error {
	plan, err := s.repo.Get(ctx, id)
	if err != nil {
		return err
	}
	if err := plan.CheckRenewable(actor); err != nil {
		return err
	}
	return s.repo.Renew(ctx, id, plan.Version)
}
```

**验证**　连续查看两次资料，到期时间保持不变。续订写入失败时，调用方能收到失败结果。查询过程中的指标记录不属于这里的业务写入。

## 5. 回到第一个做错决定的位置

归档后的项目仍显示在活动列表中。排查发现写入方只设置了归档时间，列表、搜索和统计都按状态判断。约定状态是权威来源，归档时间只用于展示。

**反例**　给列表添加过滤条件，搜索与统计仍会出错。

```go
func visible(p Project) bool {
	return p.State == Active && p.ArchivedAt == nil
}
```

**正例**　在归档操作内维护状态和时间，由已有保存流程在同一次条件写入中持久化两者。

```go
func (p *Project) Archive(now time.Time) error {
	if p.State != Active {
		return ErrNotActive
	}
	p.State = Archived
	p.ArchivedAt = &now
	return nil
}
```

修复写入只影响后续操作。历史矛盾数据要先查清范围和可信依据，按授权另行修复。若迁移期必须兼容旧数据，把兼容逻辑集中在读取边界，记录移除条件。

**验证**　重新从存储读取状态，核对活动列表、搜索和统计。存在异步索引时按约定的同步时限检查。

## 6. 只拦截影响交付的错误

导出服务已经按权限读取目标版本的文件。调用方只要求能下载主文件，预览图是可选项。

**反例**　固定的历史路径、额外摘要和可选预览都成了交付门槛。

```go
if !strings.HasPrefix(file.Key, "v1/") ||
	file.SHA256 == "" || file.PreviewKey == "" {
	return Download{}, ErrInvalidFile
}
return store.Open(ctx, file.Key)
```

**正例**　使用已授权的存储对象键，保留主文件打开失败的原因。

```go
download, err := store.Open(ctx, file.Key)
if err != nil {
	return Download{}, fmt.Errorf("open export: %w", err)
}
return download, nil
```

这里的对象键来自可信存储记录。若外部可以传入任意地址，仍需限制访问目标。若契约要求校验文件内容，则应核验可信摘要，单看摘要字段非空也不能证明完整性。

**验证**　合法文件迁移到新路径且没有预览时仍能下载。无权访问的请求在读取前被拒绝，文件缺失时返回可识别的失败。

## 7. 查不到与查询失败要能区分

调用方只在查询成功且没有记录时展示空列表。

**反例**　数据库超时后，页面误报没有记录。

```go
rows, err := repo.List(ctx, accountID)
if err != nil {
	return []Entry{}, nil
}
return rows, nil
```

**正例**　保留调用方需要识别的错误，成功时沿用仓库的空结果约定。

```go
rows, err := repo.List(ctx, accountID)
if err != nil {
	return nil, fmt.Errorf("list entries: %w", err)
}
return rows, nil
```

**验证**　成功无记录与超时走不同路径。若上层依赖 `errors.Is` 判断超时，包装后仍然能识别。对外响应再按接口契约转换。

## 8. 批量读取要保留原始语义

本例的输入长度不超过单批上限。输出和输入一一对应，重复编号保留，缺失任何商品都要报错。

**反例**　每个编号发起一次远程请求，重复编号也重复查询。

```go
items := make([]Item, 0, len(ids))
for _, id := range ids {
	item, err := catalog.Get(ctx, id)
	if err != nil {
		return nil, err
	}
	items = append(items, item)
}
return items, nil
```

**正例**　批量接口接受重复编号，按编号返回映射。依据原始输入重建结果。

```go
items := make([]Item, 0, len(ids))
if len(ids) == 0 {
	return items, nil
}
byID, err := catalog.BatchGet(ctx, ids)
if err != nil {
	return nil, err
}
for _, id := range ids {
	item, ok := byID[id]
	if !ok {
		return nil, ErrItemNotFound
	}
	items = append(items, item)
}
return items, nil
```

**验证**　输入 `[3, 1, 3]`，下游只返回两条且顺序不定，输出仍为三条且顺序一致。空输入不发请求。若下游能返回逐项错误，先区分缺失和依赖失败。

## 9. 把并发约束落在写入处

两个请求可能同时抢占同一待处理任务。下面使用支持 `?` 占位符和 `RowsAffected` 的数据库，任务编号为唯一键。

**反例**　两个请求都可能读到待处理状态，随后互相覆盖执行者。

```go
job, err := repo.Get(ctx, id)
if err != nil {
	return err
}
if job.State != Pending {
	return ErrNotClaimable
}
return repo.SetRunning(ctx, id, worker)
```

**正例**　把前置状态放进更新条件，只让实际修改成功的请求继续。

```go
func claim(ctx context.Context, db *sql.DB, id int64, worker string) error {
	result, err := db.ExecContext(ctx,
		"UPDATE jobs SET state = ?, worker = ? WHERE id = ? AND state = ?",
		Running, worker, id, Pending)
	if err != nil {
		return fmt.Errorf("claim job: %w", err)
	}
	n, err := result.RowsAffected()
	if err != nil {
		return fmt.Errorf("read claim result: %w", err)
	}
	if n == 0 {
		return ErrNotClaimable
	}
	return nil
}
```

本例允许把任务不存在和状态不符统一为不可领取。若提交结果未知，先核实归属和本次领取标识，不要直接开始执行。任务可重新入队时，另查是否需要用版本区分不同轮次。

**验证**　对真实存储中的同一待处理任务同时发起两次领取，只有一方成功，最终记录的执行者与成功方一致。

## 10. 让测试能发现目标缺陷

重复投递同一事件只应产生一条通知任务。同一用户的另一事件应独立生效。测试夹具使用隔离的空任务表，处理函数返回时事务已提交。

**反例**　只断言处理成功。即使每次都插入新任务，测试仍能通过。

```go
for _, event := range []Event{first, first} {
	if err := service.Handle(ctx, event); err != nil {
		t.Fatal(err)
	}
}
```

**正例**　保留真实去重和写入逻辑，从独立读取路径检查每个事件的任务数。

```go
first := Event{ID: "a", UserID: 7}
second := Event{ID: "b", UserID: 7}

for _, event := range []Event{first, first, second} {
	if err := service.Handle(ctx, event); err != nil {
		t.Fatal(err)
	}
}
for _, id := range []string{first.ID, second.ID} {
	n, err := tasks.CountByEvent(ctx, id)
	if err != nil {
		t.Fatal(err)
	}
	if n != 1 {
		t.Errorf("event %q: got %d tasks, want 1", id, n)
	}
}
```

**验证范围**　移除去重后，事件 a 会产生两条任务。误用用户编号去重时，事件 b 会消失。这组断言能捕获两种错误，但没有证明通知已送达。若契约还包括实际送达，需另查接收端的通知内容、数量和重试后的结果。
