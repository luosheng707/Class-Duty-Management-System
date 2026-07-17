from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import random
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-this-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///duty_system.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = '请先登录'

# 数据库模型
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'admin' 或 'student'
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def is_authenticated(self):
        return True

    def is_active(self):
        return True

    def is_anonymous(self):
        return False

    def get_id(self):
        return str(self.id)

    @property
    def is_admin(self):
        return self.role == 'admin'


class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    student_number = db.Column(db.String(20), unique=True, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # 关联
    user = db.relationship('User', backref='student_profile', uselist=False)
    duty_assignments = db.relationship('DutyAssignment', backref='student', lazy=True)


class DutySchedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    cycle_id = db.Column(db.Integer, db.ForeignKey('duty_cycle.id'), nullable=True)
    published = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    assignments = db.relationship('DutyAssignment', backref='schedule', lazy=True, cascade='all, delete-orphan')


class DutyCycle(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    cycle_days = db.Column(db.Integer, nullable=False)  # 循环天数
    start_date = db.Column(db.Date, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    schedules = db.relationship('DutySchedule', backref='cycle', lazy=True)


class DutyTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)  # 扫地、擦黑板、拖地、清理垃圾、整理桌椅
    description = db.Column(db.String(200), nullable=True)
    
    assignments = db.relationship('DutyAssignment', backref='task', lazy=True)


class DutyAssignment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    schedule_id = db.Column(db.Integer, db.ForeignKey('duty_schedule.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey('duty_task.id'), nullable=False)
    swapped_with = db.Column(db.Integer, nullable=True)  # 换班记录
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint('schedule_id', 'student_id', name='unique_schedule_student'),)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# 任务初始化
def init_tasks():
    tasks = ['扫地', '擦黑板', '拖地', '清理垃圾', '整理桌椅']
    for task_name in tasks:
        if not DutyTask.query.filter_by(name=task_name).first():
            task = DutyTask(name=task_name)
            db.session.add(task)
    db.session.commit()


# 路由
@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('student_dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            next_page = request.args.get('next')
            if current_user.is_admin:
                return redirect(next_page or url_for('admin_dashboard'))
            else:
                return redirect(next_page or url_for('student_dashboard'))
        else:
            flash('用户名或密码错误', 'error')
    
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        role = request.form.get('role', 'student')
        student_name = request.form.get('student_name', '').strip()
        student_number = request.form.get('student_number', '').strip()
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'error')
            students = Student.query.all() if role == 'student' else []
            return render_template('register.html', students=students, role=role)
        
        user = User(username=username, role=role)
        user.set_password(password)
        
        # 如果是学生角色，尝试关联学生记录
        if role == 'student':
            student = None
            # 优先通过学号查找
            if student_number:
                student = Student.query.filter_by(student_number=student_number).first()
                if student and student.user:
                    flash('该学号已被其他账号关联', 'error')
                    students = Student.query.all()
                    return render_template('register.html', students=students, role=role)
            
            # 如果通过学号没找到，通过姓名查找（且没有关联账号的）
            if not student and student_name:
                # 查找同名的学生，且该学生没有关联用户账号
                all_students_with_name = Student.query.filter_by(name=student_name).all()
                for s in all_students_with_name:
                    if not s.user:  # 没有关联账号
                        student = s
                        break
            
            if student:
                # 关联到已有学生记录
                if student.user:
                    flash('该学生信息已被其他账号关联', 'error')
                    students = Student.query.all()
                    return render_template('register.html', students=students, role=role)
                user.student_id = student.id
            elif student_name:
                # 创建新的学生记录
                student = Student(name=student_name, student_number=student_number if student_number else None)
                db.session.add(student)
                db.session.flush()
                user.student_id = student.id
        
        db.session.add(user)
        db.session.commit()
        
        flash('注册成功，请登录', 'success')
        return redirect(url_for('login'))
    
    # 只显示未关联账号的学生
    all_students = Student.query.all()
    students = [s for s in all_students if not s.user]
    return render_template('register.html', students=students)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


# 管理员路由
@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        flash('无权限访问', 'error')
        return redirect(url_for('student_dashboard'))
    
    total_students = Student.query.count()
    total_schedules = DutySchedule.query.count()
    active_cycles = DutyCycle.query.filter_by(is_active=True).count()
    
    return render_template('admin/dashboard.html', 
                         total_students=total_students,
                         total_schedules=total_schedules,
                         active_cycles=active_cycles)


@app.route('/admin/students', methods=['GET', 'POST'])
@login_required
def admin_students():
    if not current_user.is_admin:
        flash('无权限访问', 'error')
        return redirect(url_for('student_dashboard'))
    
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'add':
            name = request.form.get('name')
            student_number = request.form.get('student_number', '').strip()
            create_account = request.form.get('create_account') == 'on'
            account_username = request.form.get('account_username', '').strip()
            account_password = request.form.get('account_password', '').strip()
            
            if not name:
                flash('请输入学生姓名', 'error')
            else:
                # 检查学号是否已存在
                if student_number and Student.query.filter_by(student_number=student_number).first():
                    flash('该学号已存在', 'error')
                else:
                    student = Student(name=name, student_number=student_number if student_number else None)
                    db.session.add(student)
                    db.session.flush()
                    
                    # 如果需要创建账号
                    if create_account:
                        if not account_username:
                            flash('请输入用户名', 'error')
                        elif not account_password:
                            flash('请输入密码', 'error')
                        elif User.query.filter_by(username=account_username).first():
                            flash('用户名已存在', 'error')
                        else:
                            user = User(username=account_username, role='student', student_id=student.id)
                            user.set_password(account_password)
                            db.session.add(user)
                            db.session.commit()
                            flash('学生添加成功，账号已创建', 'success')
                    else:
                        db.session.commit()
                        flash('学生添加成功', 'success')
        
        elif action == 'delete':
            student_id = request.form.get('student_id')
            student = Student.query.get(student_id)
            if student:
                # 如果有关联的用户账号，也一并删除
                if student.user:
                    db.session.delete(student.user)
                db.session.delete(student)
                db.session.commit()
                flash('删除成功', 'success')
    
    students = Student.query.all()
    return render_template('admin/students.html', students=students)


@app.route('/admin/schedules')
@login_required
def admin_schedules():
    if not current_user.is_admin:
        flash('无权限访问', 'error')
        return redirect(url_for('student_dashboard'))
    
    view = request.args.get('view', 'week')
    current_date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    current_date = datetime.strptime(current_date, '%Y-%m-%d').date()
    
    if view == 'week':
        start_date = current_date - timedelta(days=current_date.weekday())
        end_date = start_date + timedelta(days=6)
        schedules = DutySchedule.query.filter(
            DutySchedule.date >= start_date,
            DutySchedule.date <= end_date
        ).order_by(DutySchedule.date).all()
    else:  # month
        start_date = current_date.replace(day=1)
        if current_date.month == 12:
            end_date = current_date.replace(year=current_date.year + 1, month=1, day=1) - timedelta(days=1)
        else:
            end_date = current_date.replace(month=current_date.month + 1, day=1) - timedelta(days=1)
        schedules = DutySchedule.query.filter(
            DutySchedule.date >= start_date,
            DutySchedule.date <= end_date
        ).order_by(DutySchedule.date).all()
    
    cycles = DutyCycle.query.filter_by(is_active=True).all()
    students = Student.query.all()
    tasks = DutyTask.query.all()
    
    return render_template('admin/schedules.html',
                         schedules=schedules,
                         cycles=cycles,
                         students=students,
                         tasks=tasks,
                         view=view,
                         current_date=current_date)


@app.route('/admin/generate_schedule', methods=['POST'])
@login_required
def generate_schedule():
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': '无权限'})
    
    data = request.json
    cycle_days = int(data.get('cycle_days', 7))
    start_date_str = data.get('start_date')
    end_date_str = data.get('end_date')
    
    if not start_date_str or not end_date_str:
        return jsonify({'success': False, 'message': '请选择日期范围'})
    
    start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
    
    students = Student.query.all()
    if len(students) < 5:
        return jsonify({'success': False, 'message': '至少需要5名学生'})
    
    tasks = DutyTask.query.all()
    if len(tasks) < 5:
        return jsonify({'success': False, 'message': '任务数量不足'})
    
    # 创建循环
    cycle = DutyCycle(name=f'值班循环_{datetime.now().strftime("%Y%m%d")}', 
                     cycle_days=cycle_days,
                     start_date=start_date)
    db.session.add(cycle)
    db.session.commit()
    
    # 生成值班表
    current_date = start_date
    day_index = 0
    
    while current_date <= end_date:
        # 检查是否已存在该日期的值班表
        existing = DutySchedule.query.filter_by(date=current_date).first()
        if existing:
            current_date += timedelta(days=1)
            day_index += 1
            continue
        
        schedule = DutySchedule(date=current_date, cycle_id=cycle.id)
        db.session.add(schedule)
        db.session.flush()
        
        # 选择5名学生 - 使用循环算法确保均匀分配
        cycle_position = day_index % cycle_days
        selected_students = []
        
        # 确保学生分配的循环性和均匀性
        # 如果学生数 >= 5，直接使用循环选择；如果 < 5，会有重复（但这种情况不应该发生）
        base_index = (cycle_position * 5) % len(students)
        used_indices = set()
        
        for i in range(5):
            student_index = (base_index + i) % len(students)
            # 如果该学生已被选择，寻找下一个
            attempts = 0
            while student_index in used_indices and attempts < len(students):
                student_index = (student_index + 1) % len(students)
                attempts += 1
            used_indices.add(student_index)
            selected_students.append(students[student_index])
        
        # 随机分配任务
        task_list = list(tasks)
        random.shuffle(task_list)
        
        for i, student in enumerate(selected_students):
            assignment = DutyAssignment(
                schedule_id=schedule.id,
                student_id=student.id,
                task_id=task_list[i % len(task_list)].id
            )
            db.session.add(assignment)
        
        current_date += timedelta(days=1)
        day_index += 1
    
    db.session.commit()
    return jsonify({'success': True, 'message': '生成成功'})


@app.route('/admin/publish_schedule', methods=['POST'])
@login_required
def publish_schedule():
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': '无权限'})
    
    schedule_id = request.json.get('schedule_id')
    published = request.json.get('published', True)
    schedule = DutySchedule.query.get(schedule_id)
    
    if schedule:
        schedule.published = published
        db.session.commit()
        return jsonify({'success': True, 'message': '操作成功'})
    
    return jsonify({'success': False, 'message': '未找到值班表'})


@app.route('/admin/swap_assignment', methods=['POST'])
@login_required
def swap_assignment():
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': '无权限'})
    
    assignment1_id = request.json.get('assignment1_id')
    assignment2_id = request.json.get('assignment2_id')
    
    assignment1 = DutyAssignment.query.get(assignment1_id)
    assignment2 = DutyAssignment.query.get(assignment2_id)
    
    if assignment1 and assignment2:
        # 交换任务
        temp_task = assignment1.task_id
        assignment1.task_id = assignment2.task_id
        assignment2.task_id = temp_task
        
        # 记录换班
        assignment1.swapped_with = assignment2_id
        assignment2.swapped_with = assignment1_id
        
        db.session.commit()
        return jsonify({'success': True, 'message': '换班成功'})
    
    return jsonify({'success': False, 'message': '操作失败'})


@app.route('/admin/update_assignment', methods=['POST'])
@login_required
def update_assignment():
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': '无权限'})
    
    assignment_id = request.json.get('assignment_id')
    student_id = request.json.get('student_id')
    task_id = request.json.get('task_id')
    
    assignment = DutyAssignment.query.get(assignment_id)
    
    if assignment:
        assignment.student_id = student_id
        assignment.task_id = task_id
        db.session.commit()
        return jsonify({'success': True, 'message': '更新成功'})
    
    return jsonify({'success': False, 'message': '操作失败'})


# 学生路由
@app.route('/student/dashboard')
@login_required
def student_dashboard():
    if current_user.is_admin:
        return redirect(url_for('admin_dashboard'))
    
    # 获取学生的值班安排
    student = None
    if current_user.student_id:
        student = Student.query.get(current_user.student_id)
    
    # 获取未来一周的值班安排
    start_date = datetime.now().date()
    end_date = start_date + timedelta(days=7)
    
    assignments = []
    if student:
        assignments = DutyAssignment.query.join(DutySchedule).filter(
            DutyAssignment.student_id == student.id,
            DutySchedule.date >= start_date,
            DutySchedule.date <= end_date,
            DutySchedule.published == True
        ).order_by(DutySchedule.date).all()
    
    return render_template('student/dashboard.html', 
                         student=student,
                         assignments=assignments,
                         datetime=datetime)


@app.route('/student/schedules')
@login_required
def student_schedules():
    if current_user.is_admin:
        return redirect(url_for('admin_dashboard'))
    
    view = request.args.get('view', 'week')
    current_date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    current_date = datetime.strptime(current_date, '%Y-%m-%d').date()
    
    student = None
    if current_user.student_id:
        student = Student.query.get(current_user.student_id)
    
    if view == 'week':
        start_date = current_date - timedelta(days=current_date.weekday())
        end_date = start_date + timedelta(days=6)
        schedules = DutySchedule.query.filter(
            DutySchedule.date >= start_date,
            DutySchedule.date <= end_date,
            DutySchedule.published == True
        ).order_by(DutySchedule.date).all()
    else:
        start_date = current_date.replace(day=1)
        if current_date.month == 12:
            end_date = current_date.replace(year=current_date.year + 1, month=1, day=1) - timedelta(days=1)
        else:
            end_date = current_date.replace(month=current_date.month + 1, day=1) - timedelta(days=1)
        schedules = DutySchedule.query.filter(
            DutySchedule.date >= start_date,
            DutySchedule.date <= end_date,
            DutySchedule.published == True
        ).order_by(DutySchedule.date).all()
    
    return render_template('student/schedules.html',
                         schedules=schedules,
                         student=student,
                         view=view,
                         current_date=current_date)


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        init_tasks()
    
    app.run(debug=True)

