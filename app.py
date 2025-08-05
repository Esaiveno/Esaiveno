from flask import Flask, render_template, request, send_file, jsonify, url_for
import os
import json
from datetime import datetime
import io
import csv
import config

app = Flask(__name__)

# 从配置文件加载配置
app.config.from_object(config)

# 存储在线用户信息（使用字典存储用户ID和最后活跃时间）
online_users = {}

# 用户超时时间（秒）
USER_TIMEOUT = 600  # 10分钟无活动则视为离线

# 存储总访问人数和已访问用户ID的文件路径
VISITORS_DATA_FILE = 'visitors_data.json'

# 初始化总访问人数和已访问用户ID集合
total_visitors = 0
visited_users = set()

# 尝试从文件加载访问数据
try:
    if os.path.exists(VISITORS_DATA_FILE):
        with open(VISITORS_DATA_FILE, 'r') as f:
            visitors_data = json.load(f)
            total_visitors = visitors_data.get('total_visitors', 0)
            visited_users = set(visitors_data.get('visited_users', []))
            print(f"已加载访问数据: 总访问量 {total_visitors}, 已访问用户数 {len(visited_users)}")
    else:
        # 如果文件不存在，创建初始数据并保存
        visitors_data = {
            'total_visitors': total_visitors,
            'visited_users': list(visited_users)
        }
        with open(VISITORS_DATA_FILE, 'w') as f:
            json.dump(visitors_data, f)
        print(f"已创建初始访问数据文件: 总访问量 {total_visitors}, 已访问用户数 {len(visited_users)}")
except Exception as e:
    print(f"处理访问数据时出错: {e}")
    # 确保文件存在，即使出错也创建一个空的数据文件
    try:
        with open(VISITORS_DATA_FILE, 'w') as f:
            json.dump({'total_visitors': 0, 'visited_users': []}, f)
    except:
        pass

# 保存访问数据到文件
def save_visitors_data():
    try:
        visitors_data = {
            'total_visitors': total_visitors,
            'visited_users': list(visited_users)
        }
        with open(VISITORS_DATA_FILE, 'w') as f:
            json.dump(visitors_data, f)
        print(f"已保存访问数据: 总访问量 {total_visitors}, 已访问用户数 {len(visited_users)}")
    except Exception as e:
        print(f"保存访问数据时出错: {e}")

# 存储调查结果
survey_results = []

@app.route('/')
def index():
    # 清理超时用户
    clean_inactive_users()
    return render_template('index.html', online_users=len(online_users), total_visitors=total_visitors, config=config)

@app.route('/survey')
def survey():
    # 清理超时用户
    clean_inactive_users()
    return render_template('survey.html', online_users=len(online_users), total_visitors=total_visitors, config=config)

# 清理不活跃用户
def clean_inactive_users():
    current_time = datetime.now().timestamp()
    inactive_users = []
    
    # 找出所有超时的用户
    for user_id, last_active in online_users.items():
        if current_time - last_active > USER_TIMEOUT:
            inactive_users.append(user_id)
    
    # 从在线用户字典中移除超时用户
    for user_id in inactive_users:
        if user_id in online_users:
            del online_users[user_id]

@app.route('/submit_survey', methods=['POST'])
def submit_survey():
    data = request.form.to_dict()
    
    # 获取多选福利数据（如果有）
    benefits = request.form.getlist('benefits')
    data['benefits'] = benefits
    
    # 1. 薪资与城市消费匹配度（40%）
    income = int(data.get('income', 0))
    city_tier = data.get('city_tier', 'third')
    salary_level = data.get('salary_level', 'struggling')
    
    # 根据城市等级设置基准收入
    base_income = {
        'first': 10000,  # 一线城市基准收入
        'new_first': 8000,  # 新一线城市基准收入
        'second': 6000,  # 二线城市基准收入
        'third': 4000   # 三线及以下城市基准收入
    }
    
    # 计算薪资与城市消费匹配度分数
    income_city_ratio = min(100, (income / base_income.get(city_tier, 4000)) * 50)
    
    # 根据主观感受调整分数
    subjective_adjustment = {
        'struggling': -10,  # 勉强糊口
        'ok': 0,           # 过得去
        'comfortable': 10,  # 生活舒服
        'wealthy': 20       # 想退休还差一个亿
    }
    
    income_city_score = min(100, income_city_ratio + subjective_adjustment.get(salary_level, 0))
    
    # 2. 福利待遇完备度（25%）
    insurance_score = {
        'full': 100,    # 全额缴纳
        'partial': 60,  # 部分缴纳
        'none': 20      # 没有缴纳
    }.get(data.get('insurance', 'none'), 20)
    
    weekend_score = {
        'two_days': 100,  # 双休
        'one_day': 60,    # 单休
        'other': 30       # 其他
    }.get(data.get('weekend_policy', 'other'), 30)
    
    # 计算福利得分
    benefits_count = len(benefits)
    benefits_score = min(100, benefits_count * 20)  # 每项福利20分，最高100分
    
    welfare_score = (insurance_score * 0.4) + (weekend_score * 0.3) + (benefits_score * 0.3)
    
    # 3. 加班情况影响（15%，加班越多分越低）
    overtime_score = {
        'rarely': 100,    # 基本不加班
        'sometimes': 75,  # 偶尔加班
        'often': 50,      # 经常加班
        'always': 25      # 天天加班
    }.get(data.get('overtime', 'often'), 50)
    
    # 4. 城市等级和办公地点便利度（10%）
    location_score = {
        'core_cbd': 100,       # 城市核心CBD
        'district_cbd': 80,    # 区级CBD
        'normal_street': 60,   # 普通街道
        'industrial_park': 40  # 工业园区
    }.get(data.get('office_location', 'normal_street'), 60)
    
    # 5. 用户主观感受（10%）
    work_life_balance_score = {
        'balanced': 100,              # 非常平衡
        'sometimes_imbalanced': 60,   # 偶尔失衡
        'often_imbalanced': 30        # 经常失衡
    }.get(data.get('work_life_balance', 'sometimes_imbalanced'), 60)
    
    # 计算总分（0-100分）
    total_score = (
        income_city_score * 0.4 +
        welfare_score * 0.25 +
        overtime_score * 0.15 +
        location_score * 0.1 +
        work_life_balance_score * 0.1
    )
    
    total_score = round(total_score, 1)
    
    # 根据总分确定生活水平等级和描述
    if total_score >= 80:
        level = "幸福指数爆表"
        description = "薪资和福利双丰收，生活美滋滋，随时可以考虑退休养老。你的生活水平让人羡慕，继续保持这种状态，偶尔也别忘了享受生活！"
    elif total_score >= 60:
        level = "生活小康快乐组"
        description = "工资和福利还行，工作生活还能平衡，继续加油！你的生活状态不错，有稳定的收入和一定的生活质量，再接再厉，未来可期！"
    elif total_score >= 40:
        level = "还算过得去"
        description = "钱包总是不够用，偶尔加班狗，别忘了给自己放个假。生活有点紧张但还能应付，建议关注收支平衡，提升技能增加收入。"
    else:
        level = "生活压力山大"
        description = "社畜模式全开，记得多喝水，别太累！工作与生活的平衡需要调整，也许是时候考虑换个环境或提升自己的竞争力了。"
    
    # 生成结果
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    result = {
        'timestamp': timestamp,
        'data': data,
        'income_city_score': income_city_score,
        'welfare_score': welfare_score,
        'overtime_score': overtime_score,
        'location_score': location_score,
        'work_life_balance_score': work_life_balance_score,
        'total_score': total_score,
        'level': level,
        'description': description
    }
    
    # 保存结果
    survey_results.append(result)
    
    return render_template('result.html', result=result, online_users=len(online_users_ips), config=config)

@app.route('/download_result/<timestamp>')
def download_result(timestamp):
    # 查找对应时间戳的结果
    result = None
    for r in survey_results:
        if r['timestamp'] == timestamp:
            result = r
            break
    
    if not result:
        return "结果未找到", 404
    
    # 创建CSV文件
    output = io.StringIO()
    writer = csv.writer(output)
    
    # 写入标题行
    writer.writerow(['项目', '值'])
    writer.writerow(['评估时间', result['timestamp']])
    writer.writerow(['生活水平等级', result['level']])
    writer.writerow(['描述', result['description']])
    writer.writerow(['薪资与城市匹配度得分', result['income_city_score']])
    writer.writerow(['福利待遇完备度得分', result['welfare_score']])
    writer.writerow(['加班情况影响得分', result['overtime_score']])
    writer.writerow(['城市与办公便利度得分', result['location_score']])
    writer.writerow(['主观感受得分', result['work_life_balance_score']])
    writer.writerow(['生活舒适度综合评分', result['total_score']])
    
    # 写入详细数据
    writer.writerow(['月薪', result['data']['income']])
    
    # 工资稳定性
    salary_stability_map = {
        'very_stable': '非常稳定',
        'floating': '有浮动',
        'unstable': '不稳定，靠提成'
    }
    writer.writerow(['工资稳定性', salary_stability_map.get(result['data'].get('salary_stability'), '未知')])
    
    # 休息制度
    weekend_policy_map = {
        'two_days': '双休',
        'one_day': '单休',
        'other': '其他'
    }
    writer.writerow(['休息制度', weekend_policy_map.get(result['data'].get('weekend_policy'), '未知')])
    
    # 五险一金
    insurance_map = {
        'full': '全额缴纳',
        'partial': '部分缴纳',
        'none': '没有缴纳'
    }
    writer.writerow(['五险一金', insurance_map.get(result['data'].get('insurance'), '未知')])
    
    # 福利
    benefits = result['data'].get('benefits', [])
    if isinstance(benefits, list):
        benefits_str = ', '.join(benefits) if benefits else '无额外福利'
    else:
        benefits_str = benefits if benefits else '无额外福利'
    writer.writerow(['福利', benefits_str])
    
    # 加班情况
    overtime_map = {
        'rarely': '基本不加班',
        'sometimes': '偶尔加班',
        'often': '经常加班',
        'always': '天天加班'
    }
    writer.writerow(['加班情况', overtime_map.get(result['data'].get('overtime'), '未知')])
    
    # 城市级别
    city_tier_map = {
        'first': '一线城市',
        'new_first': '新一线城市',
        'second': '二线城市',
        'third': '三线及以下城市'
    }
    writer.writerow(['城市级别', city_tier_map.get(result['data'].get('city_tier'), '未知')])
    
    # 办公地点
    office_location_map = {
        'core_cbd': '城市核心CBD',
        'district_cbd': '区级CBD',
        'normal_street': '普通街道',
        'industrial_park': '工业园区'
    }
    writer.writerow(['办公地点', office_location_map.get(result['data'].get('office_location'), '未知')])
    
    # 工资与生活水平匹配度
    salary_level_map = {
        'struggling': '勉强糊口',
        'ok': '过得去',
        'comfortable': '生活舒服',
        'wealthy': '想退休还差一个亿'
    }
    writer.writerow(['工资与生活水平匹配度', salary_level_map.get(result['data'].get('salary_level'), '未知')])
    
    # 工作生活平衡感
    work_life_balance_map = {
        'balanced': '非常平衡',
        'sometimes_imbalanced': '偶尔失衡',
        'often_imbalanced': '经常失衡'
    }
    writer.writerow(['工作生活平衡感', work_life_balance_map.get(result['data'].get('work_life_balance'), '未知')])
    
    # 未来城市选择
    future_choice_map = {
        'stay': '留在当前城市',
        'bigger_city': '去更大城市',
        'hometown': '回老家',
        'small_city': '去小城市养老'
    }
    writer.writerow(['未来城市选择', future_choice_map.get(result['data'].get('future_choice'), '未知')])
    
    # 准备下载
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8-sig')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'生活水平评估_{timestamp}.csv'
    )

@app.route('/online_users')
def get_online_users():
    # 清理超时用户
    clean_inactive_users()
    return jsonify({
        'count': len(online_users),
        'total_visitors': total_visitors
    })

@app.route('/user_connect', methods=['POST'])
def user_connect():
    global total_visitors
    
    # 获取用户IP地址
    user_ip = request.remote_addr
    
    # 获取请求数据
    data = request.json
    uuid = data.get('uuid', '')
    fingerprint = data.get('fingerprint', '')
    
    # 创建用户唯一标识（IP + 指纹 + UUID）
    user_id = f"{user_ip}_{fingerprint}_{uuid}"
    
    # 更新用户活跃时间
    online_users[user_id] = datetime.now().timestamp()
    
    # 更新总访问人数（如果是新用户）
    if user_id not in visited_users:
        visited_users.add(user_id)
        total_visitors += 1
        # 保存访问数据
        save_visitors_data()
    
    return jsonify({'success': True, 'total_visitors': total_visitors})

@app.route('/user_disconnect', methods=['POST'])
def user_disconnect():
    # 获取用户IP地址
    user_ip = request.remote_addr
    
    # 获取请求数据
    try:
        data = request.get_json()
        uuid = data.get('uuid', '')
        fingerprint = data.get('fingerprint', '')
        
        # 创建用户唯一标识
        user_id = f"{user_ip}_{fingerprint}_{uuid}"
        
        # 如果用户ID在字典中，则移除
        if user_id in online_users:
            del online_users[user_id]
    except:
        # 如果无法解析JSON，尝试使用IP地址匹配
        for user_id in list(online_users.keys()):
            if user_id.startswith(user_ip):
                del online_users[user_id]
    
    return jsonify({'success': True})

@app.route('/user_heartbeat', methods=['POST'])
def user_heartbeat():
    # 获取用户IP地址
    user_ip = request.remote_addr
    
    # 获取请求数据
    data = request.json
    uuid = data.get('uuid', '')
    fingerprint = data.get('fingerprint', '')
    
    # 创建用户唯一标识
    user_id = f"{user_ip}_{fingerprint}_{uuid}"
    
    # 更新用户活跃时间
    online_users[user_id] = datetime.now().timestamp()
    
    return jsonify({'success': True})

# 注册应用关闭时的处理函数
@app.teardown_appcontext
def save_data_on_shutdown(exception=None):
    # 保存访问数据
    save_visitors_data()

# 定期保存数据的函数（每小时保存一次）
def scheduled_save():
    save_visitors_data()
    # 一小时后再次保存
    import threading
    threading.Timer(3600, scheduled_save).start()

if __name__ == '__main__':
    # 启动定期保存数据的任务
    scheduled_save()
    
    # 设置host为0.0.0.0使其可以在公网访问，port可以根据需要修改
    app.run(host='0.0.0.0', port=5000, debug=True)