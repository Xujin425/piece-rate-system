import os
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
import json
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'dev-secret-key-123456')


class PieceRateSystem:
    def __init__(self):
        self.current_user = None
        self.user_type = None
        self.data_file = "piece_rate_data.json"
        self.load_data()

    def load_data(self):
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    self.data = json.load(f)
                return # 如果成功读取，直接返回
            except Exception as e:
                print(f"读取数据文件失败: {e}")
                # 继续执行初始化
        # 如果文件不存在或读取失败，初始化数据
        self.initialize_data()

    def initialize_data(self):
        self.data = {
            "admin": {"password": "admin123"},
            "employees": [
                {"id": "E001", "name": "张三", "password": "123456"},
                {"id": "E002", "name": "李四", "password": "123456"}
            ],
            "products": [
                {
                    "id": "P001",
                    "name": "产品A",
                    "remark": "测试产品",
                    "processes": [
                        {"name": "工序1", "price": "10.0", "quantity": "100"},
                        {"name": "工序2", "price": "15.0", "quantity": "80"}
                    ]
                }
            ],
            "tasks": [
                {
                    "id": "T001",
                    "name": "测试任务",
                    "product_id": "P001",
                    "publish_time": datetime.now().strftime("%Y-%m-%d"),
                    "deadline": (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d"),
                    "status": "已发布"
                }
            ],
            "work_records": []
        }
        self.save_data()

    def save_data(self):
        with open(self.data_file, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    def login(self, username, password):
        if username == "admin":
            if self.data["admin"]["password"] == password:
                self.current_user = "admin"
                self.user_type = "admin"
                return True, "管理员"
            return False, "管理员密码错误"

        for employee in self.data["employees"]:
            if employee["name"] == username:
                if employee["password"] == password:
                    self.current_user = employee["id"]
                    self.user_type = "employee"
                    return True, employee["name"]
                else:
                    return False, "密码错误"

        return False, "用户名或密码错误"

    def get_employee_name_by_id(self, employee_id):
        for employee in self.data["employees"]:
            if employee["id"] == employee_id:
                return employee["name"]
        return "未知员工"

    def get_remaining_quantity(self, task_id, process_name):
        task = None
        for t in self.data["tasks"]:
            if t["id"] == task_id:
                task = t
                break

        if not task:
            return 0

        product = None
        for p in self.data["products"]:
            if p["id"] == task["product_id"]:
                product = p
                break

        if not product:
            return 0

        task_quantity = 0
        for process in product.get("processes", []):
            if process["name"] == process_name:
                task_quantity = int(process["quantity"])
                break

        reported_quantity = 0
        for record in self.data["work_records"]:
            if record["task_id"] == task_id and record["process_name"] == process_name:
                reported_quantity += int(record["quantity"])

        return max(0, task_quantity - reported_quantity)

    def get_process_price(self, task_id, process_name):
        task = None
        for t in self.data["tasks"]:
            if t["id"] == task_id:
                task = t
                break

        if not task:
            return 0

        product = None
        for p in self.data["products"]:
            if p["id"] == task["product_id"]:
                product = p
                break

        if not product:
            return 0

        for process in product.get("processes", []):
            if process["name"] == process_name:
                return float(process["price"])

        return 0

    def withdraw_work_record(self, record_id):
        for record in self.data["work_records"]:
            if record["id"] == record_id:
                self.data["work_records"].remove(record)
                self.save_data()
                return True
        return False


system = PieceRateSystem()


@app.route('/')
def index():
    if 'user_id' in session:
        if session['user_type'] == 'admin':
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('employee_dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        success, message = system.login(username, password)
        if success:
            session['user_id'] = system.current_user
            session['user_type'] = system.user_type
            session['user_name'] = message

            if system.user_type == 'admin':
                return jsonify({'success': True, 'redirect': url_for('admin_dashboard')})
            else:
                return jsonify({'success': True, 'redirect': url_for('employee_dashboard')})
        else:
            return jsonify({'success': False, 'message': message})

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/admin/dashboard')
def admin_dashboard():
    if session.get('user_type') != 'admin':
        return redirect(url_for('login'))
    return render_template('admin_dashboard.html')


@app.route('/admin/employees')
def employee_management():
    if session.get('user_type') != 'admin':
        return redirect(url_for('login'))
    return render_template('employee_management.html', employees=system.data["employees"])


@app.route('/admin/products')
def product_management():
    if session.get('user_type') != 'admin':
        return redirect(url_for('login'))
    return render_template('product_management.html', products=system.data["products"])


@app.route('/admin/tasks')
def task_management():
    if session.get('user_type') != 'admin':
        return redirect(url_for('login'))

    product_names = {}
    for product in system.data["products"]:
        product_names[product["id"]] = product["name"]

    return render_template('task_management.html',
                           tasks=system.data["tasks"],
                           products=system.data["products"],
                           product_names=product_names)


@app.route('/admin/work-records')
def work_record_management():
    if session.get('user_type') != 'admin':
        return redirect(url_for('login'))

    work_records = []
    for record in system.data["work_records"]:
        employee_name = system.get_employee_name_by_id(record["employee_id"])

        task_name = ""
        product_name = ""
        for task in system.data["tasks"]:
            if task["id"] == record["task_id"]:
                task_name = task["name"]
                for product in system.data["products"]:
                    if product["id"] == task["product_id"]:
                        product_name = product["name"]
                        break
                break

        price = system.get_process_price(record["task_id"], record["process_name"])
        amount = price * int(record["quantity"])

        work_records.append({
            "id": record["id"],
            "employee_name": employee_name,
            "task_name": task_name,
            "product_name": product_name,
            "process_name": record["process_name"],
            "quantity": record["quantity"],
            "price": f"{price:.2f}",
            "amount": f"{amount:.2f}",
            "work_time": record["work_time"],
            "status": record["status"]
        })

    return render_template('work_record_management.html', work_records=work_records)


@app.route('/employee/dashboard')
def employee_dashboard():
    if session.get('user_type') != 'employee':
        return redirect(url_for('login'))

    employee_name = system.get_employee_name_by_id(session['user_id'])
    return render_template('employee_dashboard.html', employee_name=employee_name)


@app.route('/employee/tasks')
def employee_task_list():
    if session.get('user_type') != 'employee':
        return redirect(url_for('login'))

    available_tasks = []
    for task in system.data["tasks"]:
        if task["status"] != "已发布":
            continue

        product_name = ""
        for product in system.data["products"]:
            if product["id"] == task["product_id"]:
                product_name = product["name"]
                break

        available_tasks.append({
            "id": task["id"],
            "name": task["name"],
            "product_name": product_name,
            "publish_time": task["publish_time"],
            "deadline": task["deadline"]
        })

    return render_template('employee_task_list.html', tasks=available_tasks)


@app.route('/employee/work-records')
def employee_work_records():
    if session.get('user_type') != 'employee':
        return redirect(url_for('login'))

    my_records = []
    for record in system.data["work_records"]:
        if record["employee_id"] != session['user_id']:
            continue

        task_name = ""
        product_name = ""
        for task in system.data["tasks"]:
            if task["id"] == record["task_id"]:
                task_name = task["name"]
                for product in system.data["products"]:
                    if product["id"] == task["product_id"]:
                        product_name = product["name"]
                        break
                break

        price = system.get_process_price(record["task_id"], record["process_name"])
        amount = price * int(record["quantity"])

        my_records.append({
            "id": record["id"],
            "task_name": task_name,
            "product_name": product_name,
            "process_name": record["process_name"],
            "quantity": record["quantity"],
            "price": f"{price:.2f}",
            "amount": f"{amount:.2f}",
            "work_time": record["work_time"],
            "status": record["status"]
        })

    return render_template('employee_work_records.html', work_records=my_records)


@app.route('/employee/work-submit/<task_id>')
def work_submit(task_id):
    if session.get('user_type') != 'employee':
        return redirect(url_for('login'))

    task = None
    for t in system.data["tasks"]:
        if t["id"] == task_id:
            task = t
            break

    if not task:
        flash("任务不存在")
        return redirect(url_for('employee_task_list'))

    product = None
    for p in system.data["products"]:
        if p["id"] == task["product_id"]:
            product = p
            break

    if not product:
        flash("产品不存在")
        return redirect(url_for('employee_task_list'))

    return render_template('work_submit.html', task=task, product=product)


@app.route('/api/submit-work', methods=['POST'])
def api_submit_work():
    if session.get('user_type') != 'employee':
        return jsonify({'success': False, 'message': '未授权'})

    data = request.json
    task_id = data.get('task_id')
    process_name = data.get('process_name')
    quantity = data.get('quantity')

    try:
        quantity = int(quantity)
        if quantity <= 0:
            return jsonify({'success': False, 'message': '报工数量必须大于0'})
    except ValueError:
        return jsonify({'success': False, 'message': '报工数量必须是整数'})

    remaining = system.get_remaining_quantity(task_id, process_name)
    if quantity > remaining:
        return jsonify({'success': False, 'message': f'报工数量不能超过剩余数量 {remaining}'})

    record_id = f"WR{datetime.now().strftime('%Y%m%d%H%M%S')}"

    work_record = {
        "id": record_id,
        "employee_id": session['user_id'],
        "task_id": task_id,
        "process_name": process_name,
        "quantity": quantity,
        "work_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": "已提交"
    }

    system.data["work_records"].append(work_record)
    system.save_data()

    return jsonify({'success': True, 'message': '报工提交成功'})


@app.route('/api/withdraw-work', methods=['POST'])
def api_withdraw_work():
    if session.get('user_type') != 'employee':
        return jsonify({'success': False, 'message': '未授权'})

    data = request.json
    record_id = data.get('record_id')

    success = system.withdraw_work_record(record_id)
    if success:
        return jsonify({'success': True, 'message': '报工记录已撤回'})
    else:
        return jsonify({'success': False, 'message': '撤回失败'})


@app.route('/api/get-process-info', methods=['POST'])
def api_get_process_info():
    data = request.json
    task_id = data.get('task_id')
    process_name = data.get('process_name')

    price = system.get_process_price(task_id, process_name)
    remaining = system.get_remaining_quantity(task_id, process_name)

    return jsonify({
        'price': price,
        'remaining': remaining
    })

# 在 app.py 的 API 路由部分添加以下路由

@app.route('/api/employees', methods=['POST'])
def api_add_employee():
    if session.get('user_type') != 'admin':
        return jsonify({'success': False, 'message': '未授权'})

    data = request.json
    employee_id = data.get('id')
    name = data.get('name')
    password = data.get('password')

    # 检查员工ID是否已存在
    for employee in system.data["employees"]:
        if employee["id"] == employee_id:
            return jsonify({'success': False, 'message': '员工ID已存在'})

    # 添加新员工
    new_employee = {
        "id": employee_id,
        "name": name,
        "password": generate_password_hash(password)
    }
    system.data["employees"].append(new_employee)
    system.save_data()

    return jsonify({'success': True, 'message': '员工添加成功'})


@app.route('/api/products', methods=['POST'])
def api_add_product():
    if session.get('user_type') != 'admin':
        return jsonify({'success': False, 'message': '未授权'})

    data = request.json
    product_id = data.get('id')
    name = data.get('name')
    remark = data.get('remark', '')
    processes = data.get('processes', [])

    # 检查产品ID是否已存在
    for product in system.data["products"]:
        if product["id"] == product_id:
            return jsonify({'success': False, 'message': '产品ID已存在'})

    # 添加新产品
    new_product = {
        "id": product_id,
        "name": name,
        "remark": remark,
        "processes": processes
    }
    system.data["products"].append(new_product)
    system.save_data()

    return jsonify({'success': True, 'message': '产品添加成功'})


@app.route('/api/tasks', methods=['POST'])
def api_add_task():
    if session.get('user_type') != 'admin':
        return jsonify({'success': False, 'message': '未授权'})

    data = request.json
    task_id = data.get('id')
    name = data.get('name')
    product_id = data.get('product_id')
    publish_time = data.get('publish_time')
    deadline = data.get('deadline')

    # 检查任务ID是否已存在
    for task in system.data["tasks"]:
        if task["id"] == task_id:
            return jsonify({'success': False, 'message': '任务ID已存在'})

    # 添加新任务
    new_task = {
        "id": task_id,
        "name": name,
        "product_id": product_id,
        "publish_time": publish_time,
        "deadline": deadline,
        "status": "已发布"
    }
    system.data["tasks"].append(new_task)
    system.save_data()

    return jsonify({'success': True, 'message': '任务发布成功'})


if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    host = os.getenv('HOST', '0.0.0.0')

    print("=" * 60)
    print("计件工资管理系统 - Railway部署版")
    print("=" * 60)
    print(f"运行在: http://{host}:{port}")
    print("管理员账号: admin / admin123")
    print("员工账号: 张三 / 123456")
    print("=" * 60)

    app.run(debug=False, host=host, port=port)