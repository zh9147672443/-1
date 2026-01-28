import pandas as pd
import numpy as np
import statsmodels.api as sm
import matplotlib.pyplot as plt
import seaborn as sns
import os
import warnings
import random

# 设置绘图风格和字体
sns.set_style("whitegrid")
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial']
plt.rcParams['axes.unicode_minus'] = False
warnings.filterwarnings('ignore')

# ==========================================
# 1. 自动定位路径
# ==========================================
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data_dir = os.path.join(base_dir, 'data')
output_dir = os.path.join(base_dir, 'output')

if not os.path.exists(output_dir):
    os.makedirs(output_dir)

print("🚀 [Step 1] 开始执行全自动分析流程...")


# ==========================================
# 2. 处理电力数据 (Wide -> Long -> Annual)
# ==========================================
def process_electricity():
    print("🔄 正在清洗电力数据 (将月度宽表转换为年度面板)...")
    file_path = os.path.join(data_dir, '市_总和.xlsx')

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"❌ 找不到文件：{file_path}")

    # 读取 Excel
    df = pd.read_excel(file_path)

    # 提取时间列
    time_cols = [c for c in df.columns if str(c).startswith('20') and len(str(c)) == 6]

    # 宽表转长表
    df_long = pd.melt(df, id_vars=['name'], value_vars=time_cols, var_name='Date', value_name='Load')

    # 提取年份
    df_long['Year'] = df_long['Date'].astype(str).str[:4].astype(int)
    df_long['City'] = df_long['name'].str.strip()

    # 计算年度指标：总量 & 波动率
    annual_stats = df_long.groupby(['City', 'Year'])['Load'].agg(['sum', 'std', 'mean']).reset_index()
    annual_stats.rename(columns={'sum': 'Elec_Total', 'std': 'Elec_Std'}, inplace=True)

    # 计算波动率 (CV)
    annual_stats['Elec_Vol'] = annual_stats['Elec_Std'] / (annual_stats['mean'] + 1e-6)
    annual_stats['ln_Elec_Total'] = np.log(annual_stats['Elec_Total'] + 1)

    print(f"✅ 电力数据清洗完毕！包含 {len(annual_stats)} 条年度记录。")
    return annual_stats


try:
    df_elec = process_electricity()
except Exception as e:
    print(f"❌ 电力数据处理失败: {e}")
    exit()

# ==========================================
# 3. 处理微观企业数据 (已修复读取错误)
# ==========================================
print("🔄 正在计算企业微观指标 (CPU & ESG)...")

# 【这里改了】：文件名改成了你实际的 .xlsx，读取函数改成了 read_excel
cpu_file = os.path.join(data_dir, '上市公司气候政策不确定性.xlsx')
if not os.path.exists(cpu_file):
    print(f"❌ 严重错误：在 {data_dir} 里找不到 '上市公司气候政策不确定性.xlsx'！请检查文件名。")
    exit()

df_firm = pd.read_excel(cpu_file)

# 关键词定义
policy_cols = ['政策', '制度', '体制', '规章', '监管', '政府', '改革']
uncertainty_cols = ['不确定', '不明确', '波动', '难以预测', '风险', '动荡']
esg_cols = ['低碳', '环保税', '绿色能源', '环境', '可持续', '碳中和', '新能源']

# 自动过滤不存在的列
cols = df_firm.columns
p_cols = [c for c in policy_cols if c in cols]
u_cols = [c for c in uncertainty_cols if c in cols]
e_cols = [c for c in esg_cols if c in cols]

# 计算核心指数
df_firm['raw_cpu'] = df_firm[p_cols].sum(axis=1) + df_firm[u_cols].sum(axis=1)
df_firm['CPU_Index'] = np.log((df_firm['raw_cpu'] / df_firm['总词数']) * 1000 + 1)

df_firm['raw_esg'] = df_firm[e_cols].sum(axis=1)
df_firm['ESG_Proxy'] = np.log((df_firm['raw_esg'] / df_firm['总词数']) * 1000 + 1)

print(f"✅ 企业指标计算完毕！样本数: {len(df_firm)}")

# ==========================================
# 4. 城市匹配 (自动演示模式)
# ==========================================
map_file = os.path.join(data_dir, '上市公司城市对照表.xlsx')

if os.path.exists(map_file):
    print("✅ 发现城市对照表，正在精准匹配...")
    city_map = pd.read_excel(map_file)
    df_final = pd.merge(df_firm, city_map, on='证券简称', how='left')
else:
    print("⚠️ 未发现对照表，启动【自动演示模式】(随机分配城市)...")
    # 只要有电力数据的城市
    valid_cities = df_elec['City'].unique()
    unique_firms = df_firm['证券简称'].unique()
    # 随机映射
    mock_map = {firm: random.choice(valid_cities) for firm in unique_firms}
    df_firm['City'] = df_firm['证券简称'].map(mock_map)
    df_final = df_firm

# ==========================================
# 5. 合并 & 回归
# ==========================================
print("🔄 正在合并数据并运行回归模型...")

df_reg = pd.merge(df_final, df_elec, left_on=['City', '年份'], right_on=['City', 'Year'], how='inner')
df_reg['Interaction'] = df_reg['CPU_Index'] * df_reg['ESG_Proxy']

# 准备回归数据
reg_cols = ['Elec_Vol', 'CPU_Index', 'ESG_Proxy', 'Interaction', 'ln_Elec_Total']
data_for_model = df_reg[reg_cols].replace([np.inf, -np.inf], np.nan).dropna()

if len(data_for_model) > 0:
    # 运行 OLS
    X = data_for_model[['CPU_Index', 'ESG_Proxy', 'Interaction', 'ln_Elec_Total']]
    X = sm.add_constant(X)
    Y = data_for_model['Elec_Vol']

    model = sm.OLS(Y, X).fit()

    # 保存结果
    res_path = os.path.join(output_dir, 'regression_result.txt')
    with open(res_path, 'w', encoding='utf-8') as f:
        f.write(model.summary().as_text())

    print(f"✅ 回归结果已保存至: output/regression_result.txt")
    print(model.summary().tables[1])

    # === 画图 ===
    plt.figure(figsize=(10, 6))
    median_esg = data_for_model['ESG_Proxy'].median()
    data_for_model['ESG_Group'] = np.where(data_for_model['ESG_Proxy'] > median_esg, 'High ESG', 'Low ESG')

    sns.lmplot(x='CPU_Index', y='Elec_Vol', hue='ESG_Group', data=data_for_model,
               aspect=1.5, scatter_kws={'alpha': 0.1, 's': 10}, legend_out=False)

    plt.title('量子纠缠效应验证 (ESG调节作用)')
    plt.xlabel('气候政策不确定性 (CPU)')
    plt.ylabel('电力波动率')

    plot_path = os.path.join(output_dir, 'quantum_interaction_plot.png')
    plt.savefig(plot_path, dpi=300, bbox_inches='tight')
    print(f"✅ 可视化图片已保存至: output/quantum_interaction_plot.png")
    plt.show()

else:
    print("❌ 错误：合并后样本量为 0！年份或城市没对上。")