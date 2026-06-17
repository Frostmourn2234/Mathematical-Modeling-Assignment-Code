# -*- coding: utf-8 -*-
"""
生成论文图表 —— 中文标签 + 楷体字体
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np
import os
from itertools import combinations

# ============================================================
# 字体设置 —— 优先楷体
# ============================================================
font_candidates = ['KaiTi', '楷体', 'STKaiti', 'SimHei', 'Microsoft YaHei', 'SimSun']
chosen = None
for name in font_candidates:
    for f in fm.fontManager.ttflist:
        if name.lower() in f.name.lower():
            chosen = f
            break
    if chosen:
        break

if chosen:
    plt.rcParams['font.family'] = chosen.name
    print(f"使用字体: {chosen.name}")
else:
    plt.rcParams['font.family'] = 'sans-serif'
    print("警告: 未找到中文字体")

plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['figure.dpi'] = 150

# ============================================================
# 数据
# ============================================================
s1_total, s2_total, s3_total = 347, 344, 330
s1_groups = [33, 34, 35, 35, 35, 34, 34, 36, 35, 36]
lb = 277
total_ph = 17682

s2_daily = {0: 179, 1: 285, 2: 277, 3: 287, 4: 280,
            5: 290, 6: 294, 7: 293, 8: 276, 9: 291}

group_demands = [1682, 1681, 1753, 1806, 1908, 1617, 1654, 1950, 1790, 1841]

n_single, n_split = 2298, 342

hour_labels = ['8-9','9-10','10-11','11-12','12-13','13-14',
               '14-15','15-16','16-17','17-18','18-19']

output_dir = '论文图表'
os.makedirs(output_dir, exist_ok=True)

# ============================================================
# 图1：三个方案最少临时工数对比
# ============================================================
fig, ax = plt.subplots(figsize=(8, 5.5))
labels = ['方案一\n（固定小组）', '方案二\n（按天换组）', '方案三\n（跨组排班）']
values = [s1_total, s2_total, s3_total]
colors = ['#4472C4', '#ED7D31', '#70AD47']
bars = ax.bar(labels, values, color=colors, width=0.5, edgecolor='white', linewidth=0.8)
for bar, val in zip(bars, values):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 2,
            str(val), ha='center', va='bottom', fontsize=14, fontweight='bold')
ax.axhline(y=lb, color='#C00000', linestyle='--', linewidth=1.3,
           label=f'理论下界 = {lb} 人')
ax.set_ylabel('临时工人数', fontsize=13)
ax.set_title('图1  三种方案最少临时工人数对比', fontsize=15, fontweight='bold')
ax.legend(fontsize=11)
ax.set_ylim(0, max(values) * 1.18)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
plt.tight_layout()
fig.savefig(f'{output_dir}/fig1_comparison.png', dpi=150, bbox_inches='tight')
plt.close()
print("图1 完成")

# ============================================================
# 图2：方案一各小组临时工分配
# ============================================================
fig, ax = plt.subplots(figsize=(9, 5.5))
x = np.arange(1, 11)
bars = ax.bar(x, s1_groups, color='#4472C4', edgecolor='white', linewidth=0.8, width=0.6)
for bar, val in zip(bars, s1_groups):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.3,
            str(val), ha='center', va='bottom', fontsize=12, fontweight='bold')
ax.set_xlabel('小组编号', fontsize=13)
ax.set_ylabel('临时工人数', fontsize=13)
ax.set_title('图2  方案一各小组所需临时工人数', fontsize=15, fontweight='bold')
ax.set_xticks(x)
ax.set_ylim(0, max(s1_groups) * 1.18)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
plt.tight_layout()
fig.savefig(f'{output_dir}/fig2_groups.png', dpi=150, bbox_inches='tight')
plt.close()
print("图2 完成")

# ============================================================
# 图3：各小组总需求与工人数对比
# ============================================================
fig, ax1 = plt.subplots(figsize=(9, 5.5))
x = np.arange(1, 11)
bars = ax1.bar(x - 0.2, group_demands, 0.4, color='#5B9BD5', edgecolor='white',
               linewidth=0.8, label='十日总需求（人时）')
ax1.set_xlabel('小组编号', fontsize=13)
ax1.set_ylabel('需求人时', fontsize=13, color='#5B9BD5')
ax1.tick_params(axis='y', labelcolor='#5B9BD5')
ax2 = ax1.twinx()
ax2.plot(x + 0.2, s1_groups, 'o-', color='#ED7D31', linewidth=2.5, markersize=9,
         label='所需工人数')
ax2.set_ylabel('工人数', fontsize=13, color='#ED7D31')
ax2.tick_params(axis='y', labelcolor='#ED7D31')
ax1.set_xticks(x)
lines1, labels1 = ax1.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left', fontsize=11)
ax1.set_title('图3  各小组十日总需求与所需工人数关系', fontsize=15, fontweight='bold')
ax1.spines['top'].set_visible(False)
plt.tight_layout()
fig.savefig(f'{output_dir}/fig3_demand_vs_workers.png', dpi=150, bbox_inches='tight')
plt.close()
print("图3 完成")

# ============================================================
# 图4：方案二每日在岗工人分布
# ============================================================
fig, ax = plt.subplots(figsize=(9, 5.5))
days = list(range(1, 11))
daily_vals = [s2_daily[d] for d in range(10)]
colors_daily = ['#4472C4' if v < s2_total else '#C00000' for v in daily_vals]
bars = ax.bar(days, daily_vals, color=colors_daily, edgecolor='white', linewidth=0.8, width=0.55)
for bar, val in zip(bars, daily_vals):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 2,
            str(val), ha='center', va='bottom', fontsize=11, fontweight='bold')
ax.axhline(y=s2_total, color='#C00000', linestyle='--', linewidth=1.3,
           label=f'临时工总数 = {s2_total} 人')
ax.set_xlabel('天数', fontsize=13)
ax.set_ylabel('当日上岗工人数', fontsize=13)
ax.set_title('图4  方案二每日在岗工人数分布', fontsize=15, fontweight='bold')
ax.set_xticks(days)
ax.legend(fontsize=11)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
plt.tight_layout()
fig.savefig(f'{output_dir}/fig4_daily_distribution.png', dpi=150, bbox_inches='tight')
plt.close()
print("图4 完成")

# ============================================================
# 图5：方案三跨组排班比例饼图
# ============================================================
fig, ax = plt.subplots(figsize=(7, 5.5))
sizes = [n_single, n_split]
labels = [f'单人次数\n（{n_single}人次，{n_single/(n_single+n_split)*100:.1f}%）',
          f'跨组人次\n（{n_split}人次，{n_split/(n_single+n_split)*100:.1f}%）']
colors_pie = ['#4472C4', '#70AD47']
explode = (0, 0.06)
wedges, texts, autotexts = ax.pie(sizes, explode=explode, labels=labels, colors=colors_pie,
                                   autopct='', startangle=90, textprops={'fontsize': 13})
ax.set_title('图5  方案三跨组排班使用比例', fontsize=15, fontweight='bold')
plt.tight_layout()
fig.savefig(f'{output_dir}/fig5_pie_split.png', dpi=150, bbox_inches='tight')
plt.close()
print("图5 完成")

# ============================================================
# 图6：典型单组班次模式展示
# ============================================================
def gen_patterns():
    pats = []
    for slots in combinations(range(11), 8):
        p = np.zeros(11, dtype=int)
        p[list(slots)] = 1
        m, c = 0, 0
        for v in p:
            if v == 1: c += 1; m = max(m, c)
            else: c = 0
        if m >= 4:
            pats.append(p)
    return pats

patterns = gen_patterns()
sample_idx = [0, 20, 40, 60, 80, 100, 120, 133]

fig, axes = plt.subplots(4, 2, figsize=(12, 8))
for idx, (ax_i, p_idx) in enumerate(zip(axes.flatten(), sample_idx)):
    if p_idx < len(patterns):
        p = patterns[p_idx]
        for h in range(11):
            if p[h]:
                ax_i.barh(0, 1, left=h, height=0.65, color='#4472C4', edgecolor='white', linewidth=0.3)
        # 标记连续工作
        cons, cur = 0, 0
        max_start, max_len = 0, 0
        for h in range(11):
            if p[h]: cur += 1
            else:
                if cur > max_len: max_len, max_start = cur, h - cur
                cur = 0
        if cur > max_len: max_len, max_start = cur, 11 - cur
        # 红线标出最长连续段
        ax_i.axvspan(max_start, max_start + max_len, alpha=0.15, color='#C00000')
        ax_i.set_xlim(0, 11)
        ax_i.set_ylim(-0.6, 0.6)
        ax_i.set_xticks(np.arange(11) + 0.5)
        ax_i.set_xticklabels(hour_labels, fontsize=7, rotation=45)
        ax_i.set_yticks([])
        ax_i.set_title(f'模式 {p_idx+1}', fontsize=11, fontweight='bold')
        ax_i.spines['top'].set_visible(False)
        ax_i.spines['right'].set_visible(False)
        ax_i.spines['left'].set_visible(False)

fig.suptitle('图6  八种代表性单组班次模式（蓝色=工作，红色底色=最长连续段）',
             fontsize=15, fontweight='bold', y=1.01)
plt.tight_layout()
fig.savefig(f'{output_dir}/fig6_shift_patterns.png', dpi=150, bbox_inches='tight')
plt.close()
print("图6 完成")

# ============================================================
# 图7：跨组班次模式
# ============================================================
split_pats = [
    ([0,1,2,3], [6,7,8,9],   '上午 8:00-12:00，休息 2 小时，下午 14:00-18:00'),
    ([0,1,2,3], [7,8,9,10],  '上午 8:00-12:00，休息 3 小时，下午 15:00-19:00'),
    ([1,2,3,4], [7,8,9,10],  '上午 9:00-13:00，休息 2 小时，下午 15:00-19:00'),
]

fig, axes = plt.subplots(3, 1, figsize=(11, 5))
for i, (ax_i, (b1, b2, desc)) in enumerate(zip(axes, split_pats)):
    for h in b1:
        ax_i.barh(0, 1, left=h, height=0.65, color='#4472C4', edgecolor='white',
                  label='甲组' if h == b1[0] else '')
    for h in b2:
        ax_i.barh(0, 1, left=h, height=0.65, color='#ED7D31', edgecolor='white',
                  label='乙组' if h == b2[0] else '')
    gap_start = b1[-1] + 1
    gap_end = b2[0]
    ax_i.barh(0, gap_end - gap_start, left=gap_start, height=0.35, color='#BFBFBF',
              alpha=0.6, label='休息' if i == 0 else '')
    ax_i.set_xlim(0, 11)
    ax_i.set_ylim(-0.6, 0.6)
    ax_i.set_xticks(np.arange(11) + 0.5)
    ax_i.set_xticklabels(hour_labels, fontsize=8, rotation=45)
    ax_i.set_yticks([])
    ax_i.set_title(f'跨组模式 {i+1}：{desc}', fontsize=11)
    for spine in ['top','right','left']:
        ax_i.spines[spine].set_visible(False)

handles, labels = axes[0].get_legend_handles_labels()
by_label = dict(zip(labels, handles))
fig.legend(by_label.values(), by_label.keys(), loc='lower center', ncol=3, fontsize=10)
fig.suptitle('图7  三种跨组班次模式（蓝=甲组，橙=乙组，灰=休息）',
             fontsize=15, fontweight='bold')
plt.tight_layout(rect=[0, 0.08, 1, 0.93])
fig.savefig(f'{output_dir}/fig7_split_patterns.png', dpi=150, bbox_inches='tight')
plt.close()
print("图7 完成")

# ============================================================
# 图8：灵活性递增带来的人力节省
# ============================================================
fig, ax = plt.subplots(figsize=(8.5, 5.5))
categories = ['方案一\n（固定小组）', '方案二\n（按天换组）', '方案三\n（跨组排班）']
worker_counts = [347, 344, 330]
colors_bar = ['#4472C4', '#ED7D31', '#70AD47']
bars = ax.bar(categories, worker_counts, color=colors_bar, width=0.4, edgecolor='white', linewidth=0.8)
for bar, val in zip(bars, worker_counts):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 3,
            str(val), ha='center', fontweight='bold', fontsize=14)

# 节省箭头（方案一到方案二）
ax.annotate('', xy=(1, 344), xytext=(0, 344),
            arrowprops=dict(arrowstyle='<->', color='#C00000', lw=2))
ax.text(0.5, 350, '节省 3 人（0.9%）', ha='center', fontsize=11, color='#C00000', fontweight='bold')

# 节省箭头（方案二到方案三）
ax.annotate('', xy=(2, 330), xytext=(1, 330),
            arrowprops=dict(arrowstyle='<->', color='#C00000', lw=2))
ax.text(1.5, 336, '节省 14 人（4.1%）', ha='center', fontsize=11, color='#C00000', fontweight='bold')

# 理论下界
ax.axhline(y=lb, color='gray', linestyle=':', linewidth=1.2, alpha=0.6)
ax.text(2.5, lb + 4, f'理论下界 = {lb} 人', fontsize=10, color='gray')

ax.set_ylabel('临时工人数', fontsize=13)
ax.set_title('图8  排班灵活性递增带来的人力节省', fontsize=15, fontweight='bold')
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.set_ylim(0, 395)
plt.tight_layout()
fig.savefig(f'{output_dir}/fig8_savings.png', dpi=150, bbox_inches='tight')
plt.close()
print("图8 完成")

print(f"\n全部 8 张图表已保存到 '{output_dir}/' 目录")
