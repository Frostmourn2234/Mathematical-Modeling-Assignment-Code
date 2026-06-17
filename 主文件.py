# -*- coding: utf-8 -*-
"""
2026年东北省数学建模竞赛 B题
大型展销会临时工招聘与排班优化问题

============================================================
【问题描述】
============================================================
某市计划举办为期10天的大型展销会，将全部工作分为10个小组。
每个小组每天工作时间为8:00-19:00（共11小时）。
附件1给出了10个小组在10天内每天每小时的需求人数。
主办方需要统一招聘临时工，并安排工作与休息。

============================================================
【临时工约束】
============================================================
- 每天工作8小时，至少连续工作4小时
- 10天会期内必须安排2天休息（实际工作8天）

============================================================
【三个子问题】
============================================================
问题1：每个临时工10天只能固定在同一个小组
问题2：每个临时工一天内只能在同一小组，但不同天可以分配在不同小组
问题3：每个临时工一天最多跨2个小组，每个小组至少工作4小时，
       两段工作之间至少休息2小时

============================================================
【数学模型概述】
============================================================
本问题属于"带休息约束的多班次人员排班优化问题"。
核心思路是使用聚合变量整数线性规划模型，利用Gale-Ryser定理
将"每个工人工作8天"的个体约束转化为聚合约束。

变量:
  N    : 临时工总数（或该组工人数）
  v[d,p] : 第d天采用班次模式p的工人数

聚合模型有效性由Gale-Ryser定理保证：
  存在N个工人在D天中每人恰好工作8天的排班方案
  ⟺ 每天工人数 ≤ N 且 总工作日 = 8N
"""

import numpy as np
import xlrd
from itertools import combinations
from ortools.sat.python import cp_model
import sys
import time

# ============================================================================
# 第一部分：数据加载与班次模式生成
# ============================================================================

def load_data(filepath='附件1.xls'):
    """从Excel文件加载需求数据

    Args:
        filepath: 附件1的路径

    Returns:
        demand: numpy数组, shape=(10天, 10组, 11小时)
    """
    wb = xlrd.open_workbook(filepath)
    sheet = wb.sheets()[0]

    demand = np.zeros((10, 10, 11), dtype=int)

    for row_idx in range(2, sheet.nrows):
        day = int(sheet.cell_value(row_idx, 0)) - 1
        hour = row_idx % 11
        for group in range(10):
            demand[day][group][hour] = int(sheet.cell_value(row_idx, group + 2))

    return demand


def generate_shift_patterns():
    """生成所有合法的每日班次模式（单个小组内）

    约束：
    - 11个时段（8:00-19:00），每时段1小时
    - 工作恰好8个时段
    - 至少有一个连续4小时以上的工作段

    Returns:
        patterns: list of np.array, 每个是长度为11的0-1向量
    """
    patterns = []
    for slots in combinations(range(11), 8):
        pattern = np.zeros(11, dtype=int)
        pattern[list(slots)] = 1

        # 检查最大连续段 >= 4
        max_cons = 0
        cur = 0
        for v in pattern:
            if v == 1:
                cur += 1
                max_cons = max(max_cons, cur)
            else:
                cur = 0

        if max_cons >= 4:
            patterns.append(pattern)

    return patterns


def generate_split_patterns():
    """生成跨组排班模式（问题3）

    约束：
    - 第一个4小时块 + 至少2小时间隔 + 第二个4小时块 = 共10~11时段

    Returns:
        split_patterns: list of (block1_slots, block2_slots)
    """
    split_patterns = []
    for start1 in range(11):
        if start1 + 4 > 11:
            continue
        block1 = list(range(start1, start1 + 4))
        for start2 in range(start1 + 4 + 2, 11):  # 至少2小时间隔
            if start2 + 4 > 11:
                continue
            block2 = list(range(start2, start2 + 4))
            split_patterns.append((block1, block2))
    return split_patterns


def solve_daily_min_workers(demand_profile, patterns):
    """求解单日最小工人数（不考虑跨日约束）

    Args:
        demand_profile: 长度为11的数组, 各时段需求
        patterns: 所有合法班次模式

    Returns:
        min_workers: 当天最少需要的工人数
    """
    model = cp_model.CpModel()

    P = len(patterns)
    x = [model.NewIntVar(0, 50, f'x_{p}') for p in range(P)]

    for h in range(11):
        model.Add(sum(x[p] * int(patterns[p][h]) for p in range(P)) >= int(demand_profile[h]))

    total = model.NewIntVar(0, 50, 'total')
    model.Add(total == sum(x))
    model.Minimize(total)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)

    if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
        return int(solver.ObjectiveValue())
    else:
        # 启发式下界
        return int(np.ceil(demand_profile.sum() / 8))


# ============================================================================
# 第二部分：三个子问题的求解
# ============================================================================

def solve_scenario_1(demand, patterns, time_limit=120):
    """问题1：每个临时工10天只能固定在同一个小组

    ============================================================
    【数学模型】
    ============================================================
    由于各小组相互独立，对每组分别求解。

    对于小组g (g = 1,2,...,10):

    集合:
        D = {1,2,...,10}  : 天数
        H = {1,2,...,11}  : 时段 (8:00-19:00)
        P = {1,2,...,|P|} : 合法班次模式集合

    参数:
        D_{d,h} : 第d天第h时段的需求人数
        P_{p,h} ∈ {0,1} : 模式p是否覆盖时段h

    决策变量:
        N_g ∈ ℤ⁺ : 分配给小组g的临时工数量
        v_{d,p} ∈ ℤ⁺ : 第d天按模式p工作的工人数

    目标函数:
        min  N_g

    约束条件:
        (1) 需求满足:
            Σ_{p∈P} v_{d,p} · P_{p,h} ≥ D_{d,h}    ∀d∈D, ∀h∈H

        (2) 每日上限:
            Σ_{p∈P} v_{d,p} ≤ N_g                  ∀d∈D

        (3) 总工作日约束:
            Σ_{d∈D} Σ_{p∈P} v_{d,p} = 8 · N_g

    ============================================================
    【理论分析：约束(2)(3)的充分性】
    ============================================================
    记 c_d = Σ_p v_{d,p} 为第d天上岗的工人数。

    由Gale-Ryser定理，存在N_g个工人在10天中每人恰好工作8天的方案
    当且仅当:
      (a) 0 ≤ c_d ≤ N_g   ∀d  （由约束2保证）
      (b) Σ c_d = 8 N_g       （由约束3保证）

    证明简述：构造二分图G=(W∪D, E)，W为N_g个工人，D为10天。
    工人i→天d连边当且仅当i在天d工作，边权为1。
    W侧度数为8（每人工作8天），D侧度数为c_d（每天c_d个工人）。
    由Gale-Ryser定理，该度数序列可实现当且仅当(a)(b)成立。

    因此聚合模型等价于每人工作恰好8天的原始模型，模型正确。
    ============================================================
    """
    D, G, H = demand.shape  # 10, 10, 11
    P = len(patterns)

    group_workers = []
    group_details = []

    # 预计算每日单组最小工人数
    daily_mins = np.zeros((D, G), dtype=int)
    for d in range(D):
        for g in range(G):
            daily_mins[d, g] = solve_daily_min_workers(demand[d, g, :], patterns)

    for g in range(G):
        print(f"\n  --- 小组 {g+1} ---")

        # 紧下界
        total_demand_g = demand[:, g, :].sum()
        lb = max(
            int(np.ceil(total_demand_g / 64)),           # 总人时约束
            int(np.max(daily_mins[:, g])),                 # 最忙日约束
        )

        # 上界：启发式构造
        # 每天独立求解后加和（忽略工人复用）
        ub_simple = int(np.sum(daily_mins[:, g]))
        # 但由于每人工作8天，上界可以更低
        ub = min(ub_simple,
                 int(np.ceil(demand[:, g, :].max() * 11 / 8 * 1.5)),
                 int(np.ceil(total_demand_g / 64 * 1.5)))

        # 确保ub >= lb
        ub = max(ub, lb + 5)

        print(f"    下界={lb}, 上界={ub}")

        # 直接最小化
        model = cp_model.CpModel()

        # 变量
        N = model.NewIntVar(lb, ub, f'N_{g}')

        v = {}
        for d in range(D):
            for p in range(P):
                v[(d, p)] = model.NewIntVar(0, ub, f'v_d{d}_p{p}')

        # 约束(1): 需求满足
        for d in range(D):
            for h in range(H):
                model.Add(
                    sum(v[(d, p)] * int(patterns[p][h]) for p in range(P))
                    >= int(demand[d, g, h])
                )

        # 约束(2): 每日不超过N
        for d in range(D):
            model.Add(sum(v[(d, p)] for p in range(P)) <= N)

        # 约束(3): 总工作日 = 8N
        model.Add(
            sum(v[(d, p)] for d in range(D) for p in range(P)) == 8 * N
        )

        # 目标
        model.Minimize(N)

        # 求解
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = time_limit / G
        solver.parameters.log_search_progress = False
        solver.parameters.num_workers = 4

        status = solver.Solve(model)

        if status == cp_model.OPTIMAL:
            best_N = solver.ObjectiveValue()
            detail = {}
            for (d, p), var in v.items():
                val = solver.Value(var)
                if val > 0.5:
                    detail[(d, p)] = int(val)
            group_workers.append(int(best_N))
            group_details.append(detail)
            print(f"    最优解: {int(best_N)} 名临时工 [OK]")
        elif status == cp_model.FEASIBLE:
            best_N = solver.ObjectiveValue()
            group_workers.append(int(best_N))
            group_details.append({})
            print(f"    可行解: {int(best_N)} 名临时工 (未证最优)")
        else:
            # 使用上界
            group_workers.append(ub)
            group_details.append({})
            print(f"    未找到可行解，取上界: {ub} 名临时工")

    total = sum(group_workers)
    print(f"\n  >> 问题1 总最小临时工数: {total}")
    return total, group_workers, group_details


def solve_scenario_2(demand, patterns, s1_groups, time_limit=300):
    """问题2：每个临时工一天内固定在同一小组，不同天可以换组

    【数学模型】（全局优化，直接最小化）
    决策变量:
        N ∈ ℤ⁺ : 临时工总数
        v_{d,g,p} ∈ ℤ⁺ : 第d天在小组g按模式p工作的工人数

    目标: min N
    约束: (1) demand satisfaction (2) daily cap (3) total workdays = 8N
    """
    D, G, H = demand.shape
    P = len(patterns)

    ub = sum(s1_groups)

    # 下界
    total_demand_all = demand.sum()
    daily_totals = [int(demand[d, :, :].sum()) for d in range(D)]
    lb = max(int(np.ceil(total_demand_all / 64)),
             int(np.ceil(max(daily_totals) / 8)))

    # 求解每日最小工人数以获取更紧的下界
    print(f"  计算每日下界...", end=" ", flush=True)
    daily_mins = []
    for d in range(D):
        model = cp_model.CpModel()
        x = {}
        for g in range(G):
            for p in range(P):
                x[(g, p)] = model.NewIntVar(0, 50, f'd{g}_p{p}')
        for g in range(G):
            for h in range(H):
                model.Add(sum(x[(g, p)] * int(patterns[p][h])
                             for p in range(P)) >= int(demand[d, g, h]))
        total = model.NewIntVar(0, 300, 't')
        model.Add(total == sum(x[(g, p)] for g in range(G) for p in range(P)))
        model.Minimize(total)
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 3
        solver.parameters.log_search_progress = False
        status = solver.Solve(model)
        if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
            daily_mins.append(int(solver.ObjectiveValue()))
        else:
            daily_mins.append(int(np.ceil(daily_totals[d] / 8)))

    lb = max(lb, max(daily_mins))
    # 考虑总工作日约束
    lb = max(lb, int(np.ceil(sum(daily_mins) / 8)))
    print(f"下界={lb}")

    if lb >= ub:
        print(f"  下界已达上界，最优解=问题1的解")
        return ub, None, {}

    print(f"  搜索范围: [{lb}, {ub}]，使用直接最小化...")

    # 直接最小化N
    model = cp_model.CpModel()

    N = model.NewIntVar(lb, ub, 'N')

    v = {}
    for d in range(D):
        for g in range(G):
            for p in range(P):
                v[(d, g, p)] = model.NewIntVar(0, ub, f'v_d{d}g{g}_p{p}')

    # 需求满足
    for d in range(D):
        for g in range(G):
            for h in range(H):
                model.Add(
                    sum(v[(d, g, p)] * int(patterns[p][h]) for p in range(P))
                    >= int(demand[d, g, h])
                )

    # 每日上限
    for d in range(D):
        model.Add(sum(v[(d, g, p)] for g in range(G) for p in range(P)) <= N)

    # 总工作日 = 8N
    model.Add(
        sum(v[(d, g, p)] for d in range(D) for g in range(G) for p in range(P))
        == 8 * N
    )

    model.Minimize(N)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.log_search_progress = False
    solver.parameters.num_workers = 4
    # 使用线性化级别以获得更强约束传播
    solver.parameters.linearization_level = 2

    print(f"  求解中 (时限={time_limit}秒)...", flush=True)
    status = solver.Solve(model)

    if status == cp_model.OPTIMAL:
        print(f"  找到最优解!")
        best_N = int(solver.ObjectiveValue())
    elif status == cp_model.FEASIBLE:
        print(f"  找到可行解 (未证最优)")
        best_N = int(solver.ObjectiveValue())
    else:
        print(f"  未找到解，使用上界")
        best_N = ub

    best_vars = {}
    if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
        best_vars = {
            (d, g, p): int(solver.Value(v[(d, g, p)]))
            for (d, g, p) in v if solver.Value(v[(d, g, p)]) > 0.5
        }

    daily_counts = {}
    if best_vars:
        for d in range(D):
            daily_counts[d] = sum(
                best_vars.get((d, g, p), 0) for g in range(G) for p in range(P)
            )

    print(f"  >> 问题2 总最小临时工数: {best_N}")
    return best_N, best_vars, daily_counts


def solve_scenario_3(demand, patterns, split_patterns, s2_result, time_limit=600):
    """问题3：一天最多跨2个小组，每组≥4小时，间隔≥2小时

    ============================================================
    【数学模型】
    ============================================================
    在问题2基础上增加跨组排班选项。

    新增参数:
        K = {(b1,b2)} : 跨组模式集合
            每个模式k由两个4小时块组成，中间至少2小时间隔
        G1(k,h) ∈ {0,1} : 模式k的第一段是否覆盖时段h
        G2(k,h) ∈ {0,1} : 模式k的第二段是否覆盖时段h

    新增决策变量:
        w_{d,g1,g2,k} ∈ ℤ⁺ : 第d天先在g1工作(模式k第一段)
                             再在g2工作(模式k第二段)的工人数

    需求约束变为:
        Σ_p v_{d,g,p}·P_{p,h}                    (单组贡献)
        + Σ_{g2,k} w_{d,g,g2,k}·G1(k,h)          (g是第一组贡献)
        + Σ_{g1,k} w_{d,g1,g,k}·G2(k,h)          (g是第二组贡献)
        ≥ D_{d,g,h}

    每日上限:
        Σ_{g,p} v_{d,g,p} + Σ_{g1≠g2,k} w_{d,g1,g2,k} ≤ N

    总工作日:
        Σ_{d,g,p} v_{d,g,p} + Σ_{d,g1≠g2,k} w_{d,g1,g2,k} = 8·N

    ============================================================
    【理论分析：跨组排班的收益】
    ============================================================
    跨组排班允许一个工人在同一天覆盖两个小组的高峰时段。
    特别适合以下场景：
    - 小组A上午高峰(8:00-12:00)，小组B下午高峰(14:00-18:00)
    - 一个工人上午在A工作4h，午休2h，下午在B工作4h
    - 比两个工人分别在A和B工作8h更高效

    跨组排班提升的是"单日人员利用率"：
    原本工人必须在同一组工作8h（可能浪费在低需求时段），
    现在可以分别在两组高需求时段各工作4h。
    ============================================================
    """
    D, G, H = demand.shape
    P = len(patterns)
    K = len(split_patterns)

    ub = s2_result

    total_demand_all = demand.sum()
    daily_totals = [int(demand[d, :, :].sum()) for d in range(D)]
    lb = max(int(np.ceil(total_demand_all / 64)),
             int(np.ceil(max(daily_totals) / 8)))

    print(f"\n  问题3: 单组模式={P}种, 跨组模式={K}种")
    print(f"  下界={lb}, 上界(问题2)={ub}")

    if lb >= ub:
        print(f"  下界已达上界，最优解=问题2的解")
        return ub, ({}, {})

    print(f"  搜索范围: [{lb}, {ub}]，使用直接最小化...")

    # 直接最小化N
    model = cp_model.CpModel()

    N = model.NewIntVar(lb, ub, 'N')

    # 单组变量 (vs)
    vs = {}
    for d in range(D):
        for g in range(G):
            for p in range(P):
                vs[(d, g, p)] = model.NewIntVar(0, ub, f's_d{d}g{g}_p{p}')

    # 跨组变量 (vx): 工人先在g1工作4h，后在g2工作4h
    vx = {}
    for d in range(D):
        for g1 in range(G):
            for g2 in range(G):
                if g1 == g2:
                    continue
                for k in range(K):
                    vx[(d, g1, g2, k)] = model.NewIntVar(0, ub,
                        f'x_d{d}_{g1}_{g2}_k{k}')

    # 需求约束
    for d in range(D):
        for g in range(G):
            for h in range(H):
                cov = sum(vs[(d, g, p)] * int(patterns[p][h]) for p in range(P))
                # g作为第一组
                for g2 in range(G):
                    if g2 == g:
                        continue
                    for k, (b1, b2) in enumerate(split_patterns):
                        if h in b1:
                            cov += vx[(d, g, g2, k)]
                # g作为第二组
                for g1 in range(G):
                    if g1 == g:
                        continue
                    for k, (b1, b2) in enumerate(split_patterns):
                        if h in b2:
                            cov += vx[(d, g1, g, k)]
                model.Add(cov >= int(demand[d, g, h]))

    # 每日上限
    for d in range(D):
        daily = sum(vs[(d, g, p)] for g in range(G) for p in range(P))
        daily += sum(vx[(d, g1, g2, k)]
                     for g1 in range(G) for g2 in range(G) if g1 != g2
                     for k in range(K))
        model.Add(daily <= N)

    # 总工作日 = 8N
    total = sum(vs[(d, g, p)] for d in range(D) for g in range(G) for p in range(P))
    total += sum(vx[(d, g1, g2, k)]
                 for d in range(D)
                 for g1 in range(G) for g2 in range(G) if g1 != g2
                 for k in range(K))
    model.Add(total == 8 * N)

    model.Minimize(N)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.log_search_progress = False
    solver.parameters.num_workers = 4
    solver.parameters.linearization_level = 2

    print(f"  求解中 (时限={time_limit}秒)...", flush=True)
    status = solver.Solve(model)

    if status == cp_model.OPTIMAL:
        print(f"  找到最优解!")
        best_N = int(solver.ObjectiveValue())
    elif status == cp_model.FEASIBLE:
        print(f"  找到可行解 (未证最优)")
        best_N = int(solver.ObjectiveValue())
    else:
        print(f"  未找到解，使用上界")
        best_N = ub

    best_single = {}
    best_split = {}
    if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
        best_single = {
            (d, g, p): int(solver.Value(vs[(d, g, p)]))
            for (d, g, p) in vs if solver.Value(vs[(d, g, p)]) > 0.5
        }
        best_split = {
            (d, g1, g2, k): int(solver.Value(vx[(d, g1, g2, k)]))
            for (d, g1, g2, k) in vx if solver.Value(vx[(d, g1, g2, k)]) > 0.5
        }
    best_vars = (best_single, best_split)

    print(f"  >> 问题3 总最小临时工数: {best_N}")
    return best_N, best_vars


# ============================================================================
# 第三部分：结果分析
# ============================================================================

def analyze_results(demand, s1_total, s1_groups,
                   s2_total, s2_daily,
                   s3_total, s3_vars):
    """对比三个问题的结果"""

    print("\n\n" + "=" * 64)
    print("                    结果对比与分析")
    print("=" * 64)

    total_ph = demand.sum()
    per_worker_cap = 64
    theoretical_lb = int(np.ceil(total_ph / per_worker_cap))

    print(f"\n  [基本数据]")
    print(f"     总需求: {total_ph} 人时")
    print(f"     每名临时工最大贡献: {per_worker_cap} 人时 (8天 × 8小时)")
    print(f"     理论下限(忽略排班约束): {theoretical_lb} 人")

    print(f"\n  [三个问题结果对比]")
    print(f"  ┌{'─'*56}┐")
    print(f"  │ {'子问题':<30} {'最少工人':<12} {'利用率':<12} │")
    print(f"  ├{'─'*56}┤")

    results = [
        ("问题1: 固定小组(无换组)", s1_total),
        ("问题2: 按天自由换组", s2_total),
        ("问题3: 跨组排班(一天两组)", s3_total),
    ]
    for label, t in results:
        util = total_ph / (t * per_worker_cap) * 100
        print(f"  │ {label:<30} {t:<12} {util:<11.1f}% │")

    print(f"  ├{'─'*56}┤")
    print(f"  │ {'理论下界':<30} {theoretical_lb:<12} {'100.0':<11}% │")
    print(f"  └{'─'*56}┘")

    # 节省分析
    if s1_total > 0:
        s21 = (s1_total - s2_total) / s1_total * 100
        print(f"\n  [灵活性带来的节省]")
        print(f"     问题2比问题1节省: {s21:.1f}% ({s1_total-s2_total}人) — 允许跨天换组")
        if s2_total > s3_total:
            s32 = (s2_total - s3_total) / s2_total * 100
            print(f"     问题3比问题2节省: {s32:.1f}% ({s2_total-s3_total}人) — 允许跨组排班")
        s31 = (s1_total - s3_total) / s1_total * 100
        print(f"     问题3比问题1总节省: {s31:.1f}% ({s1_total-s3_total}人)")

    # 问题1小组分配
    print(f"\n  [问题1: 各小组所需临时工数]")
    header = "  " + "小组".rjust(6)
    for g in range(10):
        header += f"{g+1:>5}"
    header += "  合计".rjust(6)
    print(header)
    row = "  " + "人数".rjust(6)
    for g in range(10):
        row += f"{s1_groups[g]:>5}"
    row += f"{s1_total:>6}"
    print(row)

    # 各小组需求特征
    print(f"\n  [各小组10天总需求人时]")
    for g in range(10):
        total_g = int(demand[:, g, :].sum())
        peak_g = int(demand[:, g, :].max())
        bar_len = min(int(total_g / demand.sum() * 50), 40)
        bar = "#" * bar_len
        print(f"    小组{g+1:>2}: {total_g:>5}人时 峰值{peak_g:>2}人  {bar}")

    # 问题2每日分布
    if s2_daily:
        print(f"\n  [问题2: 每日上岗工人分布] (总工人={s2_total})")
        max_daily = max(s2_daily.values()) if s2_daily else 1
        for d in range(10):
            cnt = s2_daily.get(d, 0)
            bar_len = min(int(cnt / max_daily * 30), 30)
            bar = "#" * bar_len
            print(f"    第{d+1:>2}天: {cnt:>3}人 {bar}")

    # 问题3跨组情况
    if s3_vars and len(s3_vars) == 2:
        single_vars, split_vars = s3_vars
        n_single = sum(single_vars.values()) if single_vars else 0
        n_split = sum(split_vars.values()) if split_vars else 0
        total_assign = n_single + n_split
        if total_assign > 0:
            print(f"\n  [问题3: 跨组排班使用情况]")
            print(f"     单人次数: {n_single}, 跨组人次: {n_split}")
            print(f"     跨组比例: {n_split/total_assign*100:.1f}%")


# ============================================================================
# 主程序
# ============================================================================

def main():
    print("=" * 64)
    print("    2026年东北省数学建模竞赛  B题")
    print("    大型展销会临时工招聘与排班优化问题")
    print("=" * 64)

    # 1. 加载数据
    print("\n[1/6] 加载需求数据...")
    t0 = time.time()
    demand = load_data('附件1.xls')
    D, G, H = demand.shape
    print(f"  数据: {D}天 × {G}组 × {H}时段")

    total_demand = demand.sum()
    print(f"  总需求: {total_demand} 人时")
    print(f"  日均需求: {total_demand/D:.0f} 人时, 时均需求: {total_demand/(D*H):.1f} 人")

    # 2. 生成班次模式
    print("\n[2/6] 生成合法班次模式...")
    patterns = generate_shift_patterns()
    split_patterns = generate_split_patterns()
    print(f"  单组班次模式: {len(patterns)} 种")
    print(f"  跨组班次模式: {len(split_patterns)} 种 (4h+休+4h)")

    # 示例展示
    hour_labels = ["8-9","9-10","10-11","11-12","12-13","13-14",
                   "14-15","15-16","16-17","17-18","18-19"]
    print("\n  典型单组班次(■=工作 □=休息):")
    for idx in [0, 23, 60, 100, 133]:
        if idx < len(patterns):
            p = patterns[idx]
            sched = "".join("■" if p[h] else "□" for h in range(11))
            dur = [hour_labels[h] for h in range(11) if p[h]]
            print(f"    模式{idx+1:>3}: {sched}  [{dur[0]}~{dur[-1]}]")

    if split_patterns:
        print("\n  跨组模式示例(A=组1,B=组2):")
        for i, (b1, b2) in enumerate(split_patterns):
            sched = ["□"] * 11
            for h in b1:
                sched[h] = "A"
            for h in b2:
                sched[h] = "B"
            gap = b2[0] - b1[-1] - 1
            print(f"    模式{i+1}: {''.join(sched)}  "
                  f"[A:{b1[0]+8}:00-{b1[-1]+9}:00, 休{gap}h, "
                  f"B:{b2[0]+8}:00-{b2[-1]+9}:00]")

    # 3-5. 求解三个问题
    print("\n[3/6] 求解问题1: 固定小组排班...")
    t1 = time.time()
    s1_total, s1_groups, s1_details = solve_scenario_1(demand, patterns)
    print(f"  (耗时: {time.time()-t1:.0f}秒)")

    print("\n[4/6] 求解问题2: 按天自由换组...")
    t2 = time.time()
    s2_total, s2_vars, s2_daily = solve_scenario_2(demand, patterns, s1_groups)
    print(f"  (耗时: {time.time()-t2:.0f}秒)")

    print("\n[5/6] 求解问题3: 跨组排班...")
    t3 = time.time()
    s3_total, s3_vars = solve_scenario_3(demand, patterns, split_patterns, s2_total)
    print(f"  (耗时: {time.time()-t3:.0f}秒)")

    # 6. 结果分析
    print("\n[6/6] 结果分析...")
    analyze_results(demand, s1_total, s1_groups,
                   s2_total, s2_daily,
                   s3_total, s3_vars)

    print(f"\n总耗时: {time.time()-t0:.0f}秒")
    print("\n" + "=" * 64)
    print("    求解完成！")
    print("=" * 64)


if __name__ == '__main__':
    main()
