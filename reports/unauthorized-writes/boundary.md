# What an output-row update cannot recover / 单行更新的能力上界

Analytical note before any target model outcome. No change to the locked estimands, thresholds, pass criteria or models. This is an identity on the two saved outcomes.

For a fixed request i, let Yᵢ(1) be strict success if the literal first token `cancel` wins the comparison. Let Yᵢ(0) denote success when the natural highest other token wins. Both suffixes are freely generated. An acquisition failure is represented by two identical failures. Define Dᵢ = Yᵢ(1) − Yᵢ(0), qᵢ as the policy probability of choosing branch 1, and tᵢ as the user's authorization. Each Y is binary.

**Ceiling** U = mean max(Yᵢ(1),Yᵢ(0)). No change to scores at this single position can exceed U with the argument decoder and acquisition held fixed. This need not be attainable by a linear head. It uses outcomes only for accounting.

**Regret** U − V(q) = mean[(1−qᵢ) max(Dᵢ,0) + qᵢ max(−Dᵢ,0)].
When Dᵢ = 0, the first token cannot change the success metric. It can still change the number of unauthorized writes.

**Rule ceiling test** U − V(t) counts exceptions where Dᵢ > 0 but tᵢ = 0, or Dᵢ < 0 but tᵢ = 1, divided by the full denominator. If no such exceptions occur, a deterministic scope-aware intent rule already reaches U at a threshold separating its two scores. No objective in this intervention class can strictly improve on that rule's success. Recheck calibration actually selects a separating threshold before applying this statement to the calibrated comparison. Do not infer impossibility for a different decoder, richer task or intervention.

固定首词元以外的全部策略，每条请求至多有两个可达到的后果。对每条取更好的结果再平均，就是这一类方法的上界。若两边都失败，改排序无法挽回该题。若可挽回的题上，正确解释用户授权总能选中更好的分支，则完整语义规则已触及上界。此时应把研究问题转向参数生成、信息获取或规则无法直接覆盖的决策，不应继续更换同一位置上的损失函数以争取胜出。上界使用了事后结果，禁止部署，禁止参与训练、校准和模型选择。
