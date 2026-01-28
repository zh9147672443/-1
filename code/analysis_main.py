import os

# 1. 锁定 data 文件夹的位置
current_file_path = os.path.abspath(__file__)
project_root = os.path.dirname(os.path.dirname(current_file_path))  # 往上跳两级
data_folder = os.path.join(project_root, 'data')

print(f"🕵️‍♂️ 正在检查文件夹：{data_folder}")
print("-" * 50)

# 2. 看看里面到底有什么
if os.path.exists(data_folder):
    files = os.listdir(data_folder)
    if not files:
        print("❌ 结果：文件夹是空的！你可能没把文件拖进去。")
    else:
        print(f"✅ 发现 {len(files)} 个文件：")
        for i, f in enumerate(files):
            print(f"   [{i + 1}] {f}")  # 这里打印出来的才是真实的、绝对准确的文件名

        print("-" * 50)
        print("💡 解决办法：")
        print("请直接复制上面打印出来的文件名（包含后缀），填回到你的读取代码里。")
else:
    print(f"❌ 严重错误：data 文件夹不存在！路径是：{data_folder}")