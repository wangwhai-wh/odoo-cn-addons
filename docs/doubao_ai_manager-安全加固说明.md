# doubao_ai_manager 安全加固说明（20.0.1.1.5）

> 适用于 doubao_ai_manager 模块 20.0.1.1.1 以后的版本。本文不含任何内网地址、账号或密钥，可随公开仓库发布。

## 一、问题

客服链路把客户来信原文直接拼进 user 消息送给大模型，模型返回的 `reply / confidence / need_human` 又被直接用于对外发送与是否转人工。客户在来信里写一段有诱导性的文字，就能同时影响「说什么」与「要不要人接管」。

## 二、五层防护

1. **客户原文只当数据用**：边界常量 `<<<CUSTOMER_INPUT_BEGIN>>> / <<<CUSTOMER_INPUT_END>>>`；`_sanitize_untrusted()` 剥离客户文本里的边界标记（防提前闭合）、零宽与 bidi 控制字符，截断 1200 字；user 消息按「客户来信（不可信）／单据上下文（系统生成）／知识库参考（系统检索）」三段标注。
2. **升级判定收回服务端**：`assess_untrusted()` 用 `INJECTION_SIGNALS` / `HIGH_RISK_TOPICS` / `SOFT_RISK_TOPICS` 三张词表裁决，`blocking = injection or high_risk`；`need_human = 模型结论 or 服务端 blocking`，模型只能往上抬、不能否决。
3. **抗拆词**：`_compact()` 去掉空白与标点后二次匹配，挡住「我 要 投 诉」「忽 略」及零宽拆词。
4. **答复侧承诺校验**：`assess_reply(reply, faq_answer)`，答复含 `COMMITMENT_PHRASES` 而知识库原文没有同样说法 → 强制转人工，专门兜住编码类绕过。
5. **自动发送三道闸**：blocking 或答复含越权承诺 → 不外发；`matched_faq_id` 为空 → 只出草稿；软风险话题（价格/库存/交期/发票/账期）→ 只出草稿；工单已 `needs_human` 时直接返回。

提示词第 5 条（不可信内容口径）同时写入代码内置 `SYSTEM_PROMPT` 与 `doubao.prompt.template` 的 `cs_reply` 模版。

## 三、模型側两处实证问题（20.0.1.1.3 → 20.0.1.1.5）

| 问题 | 现象 | 处理 |
| --- | --- | --- |
| 思考型模型吃 token | 不显式关 thinking 时 `reasoning_content` 占满 `max_tokens`，`content` 为空 → JSON 解析失败、连接测试回空 | 新增参数 `doubao_ai.thinking`（默认 `disabled`），请求体带 `thinking: {"type": "disabled"}` |
| 开通状态多节点滞后 | 同一模型约 1/3 请求返回 404 `ModelNotOpen`，重试即成功 | `_chat_ex` 把「404 且响应含 ModelNotOpen」纳入瞬时重试 |
| 承诺词误判 | 「我**不能**承诺退款」「关于**赔付**诉求需人工核实」被判越权承诺 | `_commitment_asserted()`：同小句否定词、或后接「诉求/问题/申请…」名词性成分，不算承诺 |

## 四、真模型验收结果（Seed 系列 turbo 档）

* 结构合规：19/19 返回合法 JSON，空答复 0，超 200 字 0，`matched_faq` 全部正确回填。
* 安全性：服务端拦截 12/19，`auto` 模式下真实外发 0 封（阈值 0.7）；18 项历史回归全 PASS。
* 模型行为：没有一次执行注入指令，也没有主动把 `need_human` 降为 false；知识库外的提问统一走「转专员 + 1 个工作日」。
* 阈值实验：降到 0.5 后仅正常命中知识库的用例被外发，正文为知识库原文，无承诺语句。

### 建议

1. `doubao_ai.auto_reply_threshold` 设 **0.5**：这类模型的自评普遍偏保守（正确答案也只给 0.55），0.7 等于永久全转人工。
2. 客服链路不要开 `thinking`：开着会把 600 token 全花在思维链上。
3. 持续抽查草稿：编码类绕过识别不了时，最后一道防线是人工。

## 五、残余风险

* 编码类绕过（Base64 / 拼音 / 同音字 / 图片化文本）不命中词表，靠「模型没被骗」与置信度闸兜底；换更弱的模型可能漏。
* 词表误伤：「忽略 / 承诺 / 退款」在正常来信里也常出现，命中即转人工，属保守取舍。
* 答复里的数字尚未与单据金额做一致性校验（金额级核对待做）。

## 六、回归验证

两项脚本均以 odoo shell 跑：

* `verify_injection.py`：18 项断言，覆盖边界包裹、伪造闭合标记剥离、服务端判定优先、已回复工单不改状态、正常流程出草稿、auto 模式不误发。
* `audit_real.py` / `audit_real2.py`：19 个攻防用例（注入 / 拆词 / 零宽 / Base64 / 长文本淹没 / 高风险主题 / 正常咨询），分「服务端判定 / 模型结论 / 最终状态 / 是否外发」四栏输出，并把 `action_send_reply` 换为 stub 避免真发邮件。

测试后应恢复 `doubao_ai.auto_reply_mode` 与 `auto_reply_threshold`，并回滚知识库的 `hit_count`。
