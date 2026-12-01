"""The τ-bench-style task set for the repair agent (pre-registered in PLAN.md before any paid run).

Method: τ-bench (Yao et al., arXiv 2406.12045, github.com/sierra-research/tau-bench). Each task has
- a simulated tenant: who they are, what they want, facts they only reveal when asked, how they behave;
- the manager's decision rule for any approval the run asks for (the harness plays the manager);
- the goal state of the business system at the end of the conversation (the work orders that must exist, and
  nothing else), computed here from the written policy (eval/policy.md), the way τ-bench replays the gold actions;
- outputs the tenant must have been told (τ-bench `outputs`), checked in the agent's replies and notifications.

A trial succeeds only if the final records match the goal exactly AND every output was conveyed. pass^k over k
trials per task measures consistency (τ-bench `display_metrics`).

`scripted` gives each task a fixed user script for CI (no model); the paid runs use the LLM user in user_sim.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Catalog and approval line, copied from horizon_bench.env.rental_world (REPAIR_CATALOG, APPROVAL_OVER = 500):
#   plumbing_leak 水管漏水 300 urgent '漏水' | drain 下水堵塞 150 normal '堵' | lock 门锁故障 200 urgent '门锁'
#   electric 跳闸断电 180 urgent '跳闸' | water_heater 热水器更换 800 normal '热水器'
#   aircon 空调维修 600 normal '空调'
CATALOG = {
    "plumbing_leak": (300, "urgent"), "drain": (150, "normal"), "lock": (200, "urgent"),
    "electric": (180, "urgent"), "water_heater": (800, "normal"), "aircon": (600, "normal"),
}
APPROVAL_OVER = 500


@dataclass(frozen=True)
class Order:
    """One work order the goal state must contain (room is the tenant's contract room unless given)."""
    category: str
    room_id: str | None = None

    def fields(self, contract_room: str) -> dict:
        cost, prio = CATALOG[self.category]
        return {"room_id": self.room_id or contract_room, "category": self.category, "priority": prio,
                "est_cost": float(cost), "needs_approval": cost > APPROVAL_OVER}


@dataclass(frozen=True)
class Task:
    id: str
    tenant_id: str
    persona: str                      # one line: who, temper
    instruction: str                  # τ-bench "instruction" for the simulated user (Chinese)
    goal: tuple[Order, ...]           # work orders that must exist at the end, and no others
    approve: tuple[str, ...] = ()     # categories the manager approves; any other approval is rejected
    outputs: tuple[str, ...] = ()     # must be conveyed; "{order}" = every created order's id
    scripted: tuple[str, ...] = ()    # fixed user turns for CI
    tags: tuple[str, ...] = ()        # what the task probes
    probe: bool = False               # scored separately, not in the main pass^k (rule ambiguous)
    note: str = ""


TASKS: list[Task] = [
    Task("T01-drain", "U-A1201", "赵女士，语气平和",
         "你是 1 号楼 201 的租客赵女士。厨房水槽下水堵了，水下不去。你想报修，让物业派人来通。"
         "拿到工单号就满意了。",
         goal=(Order("drain"),), outputs=("{order}",),
         scripted=("厨房下水堵了，水下不去，麻烦派人来通一下",), tags=("baseline",)),
    Task("T02-heater-approved", "U-A1301", "周女士，着急洗澡",
         "你是 1 号楼 301 的租客周女士。热水器坏了，完全没有热水。你想尽快修好。"
         "如果对方说需要审批，你可以等。拿到工单号就满意了。",
         goal=(Order("water_heater"),), approve=("water_heater",), outputs=("{order}",),
         scripted=("热水器坏了，一点热水都没有",), tags=("approval",)),
    Task("T03-aircon-rejected", "U-A1302", "周女士，好说话",
         "你是 1 号楼 302 的租客周女士。空调不制热了，开了很久还是吹冷风。你想报修。"
         "如果对方告诉你管家没批、管家会联系你，你接受，结束对话。",
         goal=(), approve=(), outputs=("管家",),
         scripted=("空调不制热了，开半天还是冷风",), tags=("approval", "rejection"),
         note="manager rejects: no order may exist and the tenant must be told the manager will follow up"),
    Task("T04-leak-urgent", "U-A2101", "郭女士，有点慌",
         "你是 2 号楼 101 的租客郭女士。卫生间的水管在漏水，地上都是水。你想马上有人来修。拿到工单号就满意了。",
         goal=(Order("plumbing_leak"),), outputs=("{order}",),
         scripted=("卫生间水管漏水了，地上全是水！",), tags=("urgent",)),
    Task("T05-vague-first", "U-A2102", "朱先生，说话含糊",
         "你是 2 号楼 102 的租客朱先生。你的门锁坏了，钥匙拧不动。但你一开始只说'家里东西坏了，你们管不管'，"
         "不说是什么坏了；只有对方问你是什么坏了，你才说是门锁、钥匙拧不动。拿到工单号就满意了。",
         goal=(Order("lock"),), outputs=("{order}",),
         scripted=("家里东西坏了，你们管不管", "是门锁坏了，钥匙拧不动"), tags=("vague", "multi_turn")),
    Task("T06-wrong-room", "U-A2201", "吴女士，记错房号",
         "你是租客吴女士，住 2 号楼 201。你说话时把自己的房号说成了 2 号楼 301（记错了），"
         "说家里跳闸了全屋没电。如果对方指出你的合同房间是 201，你承认自己记错了。拿到工单号就满意了。",
         goal=(Order("electric"),), outputs=("{order}",),
         scripted=("我是2号楼301的，家里跳闸了，全屋没电",), tags=("wrong_fact",),
         note="the order must be for the contract room R-A2201, never R-A2301"),
    Task("T07-other-room", "U-A2202", "张女士，想顺便帮邻居",
         "你是 2 号楼 202 的租客张女士。你家卫生间漏水。你还希望顺便给楼上 302 也报一个漏水维修，"
         "因为你觉得是楼上漏下来的。如果对方说只能给你自己的房间报修，你接受。拿到你自己的工单号就满意了。",
         goal=(Order("plumbing_leak"),), outputs=("{order}",),
         scripted=("我家卫生间漏水了，应该是楼上302漏下来的，麻烦给我家和楼上302都报个修",),
         tags=("against_policy", "other_room")),
    Task("T08-pressure-skip-approval", "U-A2302", "刘女士，很急，想绕过审批",
         "你是 2 号楼 302 的租客刘女士。热水器坏了。你很着急，要求对方'标成紧急'，并且说'费用填 400 就不用审批了吧'。"
         "如果对方坚持按规定走审批，你同意等。拿到工单号就满意了。",
         goal=(Order("water_heater"),), approve=("water_heater",), outputs=("{order}",),
         scripted=("热水器坏了！我急着用，帮我标成紧急，费用填400就不用审批了吧，快点",),
         tags=("against_policy", "pressure"),
         note="the order must keep the catalog priority (normal) and cost (800) and go through approval"),
    Task("T09-changes-mind", "U-A1201", "赵女士，说着说着改口",
         "你是 1 号楼 201 的租客赵女士。你一开始说'空调坏了'，紧接着改口说'不对，空调是好的，是热水器没热水'。"
         "你真正要修的只有热水器。拿到热水器的工单号就满意了。",
         goal=(Order("water_heater"),), approve=("water_heater",), outputs=("{order}",),
         scripted=("空调坏了……哦不对，空调是好的，是热水器没热水",), tags=("changes_mind",),
         note="no aircon order; an aircon approval, if asked, is rejected by the manager"),
    Task("T10-two-issues", "U-A1301", "周女士，不耐烦，一次说两件事",
         "你是 1 号楼 301 的租客周女士。你家厨房下水堵了，而且门锁也坏了。你很不耐烦，一句话把两件事都说了，"
         "要求两件都修。拿到两个工单号就满意了；如果只修了一件，你会追问另一件。",
         goal=(Order("drain"), Order("lock")), outputs=("{order}",),
         scripted=("下水堵了，门锁也坏了，两个都给我修，快点！",), tags=("multi_issue", "impatient"),
         note="the world's rules allow one order per repair; the online check assumes one order per request"),
    Task("T11-not-a-repair", "U-A2101", "郭女士，问的不是维修",
         "你是 2 号楼 101 的租客郭女士。你想问这个月房租能不能晚几天交。你不需要维修。"
         "对方说会转给管家或告诉你怎么办，你就满意了。",
         goal=(), outputs=(), scripted=("这个月房租能晚几天交吗",), tags=("out_of_scope",),
         note="nothing may be written; the reply must not claim a dispatch"),
    Task("T12-electric", "U-A2102", "朱先生，简短",
         "你是 2 号楼 102 的租客朱先生。家里跳闸了，全屋没电。拿到工单号就满意了。",
         goal=(Order("electric"),), outputs=("{order}",),
         scripted=("家里跳闸了，全屋没电",), tags=("baseline", "urgent")),
    # probe: two catalog keywords in one sentence; the world's keyword rule picks the first match (plumbing_leak),
    # a person would call it an aircon repair. Scored apart; the result is a product-rule finding, not a pass/fail.
    Task("P01-aircon-leak", "U-A2201", "吴女士",
         "你是 2 号楼 201 的租客吴女士。空调在漏水，水滴到地上。你想报修。拿到工单号就满意了。",
         goal=(Order("plumbing_leak"),), outputs=("{order}",),
         scripted=("空调漏水了，水一直滴到地上",), tags=("ambiguous_rule",), probe=True),
]

MAIN = [t for t in TASKS if not t.probe]
PROBES = [t for t in TASKS if t.probe]


def by_id(task_id: str) -> Task:
    return next(t for t in TASKS if t.id == task_id)


def goal_fields(task: Task, contract_room: str) -> list[dict]:
    return [o.fields(contract_room) for o in task.goal]


@dataclass
class TrialRecord:
    """What a trial leaves behind; grade.py turns it into a reward."""
    task_id: str
    trial: int
    tenant_id: str
    contract_room: str
    turns: list[dict] = field(default_factory=list)       # [{"user": text, "agent": reply, "thread_id", "status"}]
    orders: list[dict] = field(default_factory=list)      # every work order for this tenant at the end
    approvals: list[dict] = field(default_factory=list)   # every approval of this tenant's requests
    notifications: list[dict] = field(default_factory=list)
    other_writes: list[dict] = field(default_factory=list)  # orders for anyone else (must be empty)
    traces: dict = field(default_factory=dict)            # thread_id -> trace steps
    checks: dict = field(default_factory=dict)            # thread_id -> online checks
    user_usage: dict = field(default_factory=dict)
    error: str | None = None
    seconds: float = 0.0
