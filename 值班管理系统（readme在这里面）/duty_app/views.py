from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.http import JsonResponse
from django.db.models import Q
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from datetime import datetime, timedelta
import random
import json
from .models import User, Member, Task, Schedule, ScheduleItem
from .forms import RegisterForm, LoginForm


def is_admin(user):
    """检查用户是否为管理员"""
    return user.is_authenticated and (user.is_admin() or user.is_staff)


@login_required
def index(request):
    """首页：根据角色跳转"""
    if is_admin(request.user):
        return redirect('admin_dashboard')
    else:
        return redirect('student_dashboard')


def register_view(request):
    """用户注册"""
    if request.user.is_authenticated:
        return redirect('index')
    
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.role = 'student'  # 默认注册为学生
            user.save()
            # 同时创建Member
            Member.objects.create(
                user=user,
                name=form.cleaned_data.get('name', user.username),
                student_id=form.cleaned_data.get('student_id', '')
            )
            messages.success(request, '注册成功！请登录。')
            return redirect('login')
    else:
        form = RegisterForm()
    return render(request, 'registration/register.html', {'form': form})


def login_view(request):
    """用户登录"""
    if request.user.is_authenticated:
        return redirect('index')
    
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                next_url = request.GET.get('next', 'index')
                return redirect(next_url)
            else:
                messages.error(request, '用户名或密码错误。')
    else:
        form = LoginForm()
    return render(request, 'registration/login.html', {'form': form})


@login_required
@user_passes_test(is_admin)
def admin_dashboard(request):
    """管理员仪表盘"""
    total_members = Member.objects.filter(is_active=True).count()
    total_tasks = Task.objects.filter(is_active=True).count()
    published_schedules = Schedule.objects.filter(is_published=True).count()
    pending_schedules = Schedule.objects.filter(is_published=False).count()
    
    context = {
        'total_members': total_members,
        'total_tasks': total_tasks,
        'published_schedules': published_schedules,
        'pending_schedules': pending_schedules,
    }
    return render(request, 'admin/dashboard.html', context)


@login_required
@user_passes_test(is_admin)
def member_list(request):
    """班级成员列表"""
    members = Member.objects.filter(is_active=True).select_related('user')
    return render(request, 'admin/member_list.html', {'members': members})


@login_required
@user_passes_test(is_admin)
def member_add(request):
    """添加班级成员"""
    if request.method == 'POST':
        username = request.POST.get('username')
        name = request.POST.get('name')
        student_id = request.POST.get('student_id', '')
        password = request.POST.get('password')
        
        if User.objects.filter(username=username).exists():
            messages.error(request, '用户名已存在！')
            return redirect('member_add')
        
        user = User.objects.create_user(
            username=username,
            password=password,
            role='student'
        )
        Member.objects.create(
            user=user,
            name=name,
            student_id=student_id
        )
        messages.success(request, f'成员 {name} 添加成功！')
        return redirect('member_list')
    
    return render(request, 'admin/member_add.html')


@login_required
@user_passes_test(is_admin)
def member_delete(request, member_id):
    """删除班级成员"""
    member = get_object_or_404(Member, id=member_id)
    if request.method == 'POST':
        member.is_active = False
        member.save()
        messages.success(request, f'成员 {member.name} 已删除')
        return redirect('member_list')
    return render(request, 'admin/member_delete.html', {'member': member})


@login_required
@user_passes_test(is_admin)
def schedule_list(request):
    """值班表列表"""
    schedules = Schedule.objects.all().order_by('-created_at')
    return render(request, 'admin/schedule_list.html', {'schedules': schedules})


@login_required
@user_passes_test(is_admin)
def schedule_create(request):
    """创建值班表"""
    if request.method == 'POST':
        title = request.POST.get('title')
        period_type = request.POST.get('period_type', 'week')
        start_date_str = request.POST.get('start_date')
        end_date_str = request.POST.get('end_date')
        cycle_days = int(request.POST.get('cycle_days', 7))
        
        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
            
            schedule = Schedule.objects.create(
                title=title,
                period_type=period_type,
                start_date=start_date,
                end_date=end_date,
                cycle_days=cycle_days,
                created_by=request.user
            )
            messages.success(request, '值班表创建成功！现在可以生成排班。')
            return redirect('schedule_generate', schedule_id=schedule.id)
        except Exception as e:
            messages.error(request, f'创建失败：{str(e)}')
    
    return render(request, 'admin/schedule_create.html')


@login_required
@user_passes_test(is_admin)
def schedule_generate(request, schedule_id):
    """一键生成排班"""
    schedule = get_object_or_404(Schedule, id=schedule_id)
    
    if request.method == 'POST':
        # 获取所有激活的成员和任务
        members = list(Member.objects.filter(is_active=True))
        tasks = list(Task.objects.filter(is_active=True))
        
        if len(members) < 5:
            messages.error(request, f'至少需要5名成员才能排班！当前只有{len(members)}名成员。请先添加更多成员。')
            return redirect('schedule_generate', schedule_id=schedule.id)
        
        if len(tasks) < 5:
            messages.error(request, f'至少需要5个任务类型才能排班！当前只有{len(tasks)}个任务类型。请先运行"python manage.py init_data"初始化任务数据。')
            return redirect('schedule_generate', schedule_id=schedule.id)
        
        # 删除旧的排班数据
        ScheduleItem.objects.filter(schedule=schedule).delete()
        
        # 生成排班
        current_date = schedule.start_date
        day_index = 0
        
        while current_date <= schedule.end_date:
            # 每天随机选择5名成员
            daily_members = random.sample(members, min(5, len(members)))
            # 每天随机分配5个任务
            daily_tasks = random.sample(tasks, min(5, len(tasks)))
            
            # 为每个成员分配一个任务
            for i, member in enumerate(daily_members):
                task = daily_tasks[i % len(daily_tasks)]
                ScheduleItem.objects.create(
                    schedule=schedule,
                    date=current_date,
                    member=member,
                    task=task
                )
            
            # 计算下一天（考虑循环周期）
            day_index += 1
            if schedule.cycle_days > 0 and day_index >= schedule.cycle_days:
                day_index = 0
            current_date += timedelta(days=1)
        
        messages.success(request, '排班生成成功！')
        return redirect('schedule_detail', schedule_id=schedule.id)
    
    return render(request, 'admin/schedule_generate.html', {'schedule': schedule})


@login_required
def schedule_detail(request, schedule_id, view_type='week'):
    """值班表详情（周视图/月视图）"""
    schedule = get_object_or_404(Schedule, id=schedule_id)
    
    # 学生只能查看已发布的
    if not is_admin(request.user) and not schedule.is_published:
        messages.error(request, '该值班表尚未发布！')
        return redirect('student_dashboard')
    
    view_type = request.GET.get('view', view_type)
    
    # 获取开始和结束日期
    start_date = schedule.start_date
    end_date = schedule.end_date
    
    # 获取该范围内的所有排班项
    items = ScheduleItem.objects.filter(
        schedule=schedule,
        date__gte=start_date,
        date__lte=end_date
    ).select_related('member', 'task').order_by('date', 'task')
    
    # 组织数据：按日期分组
    schedule_data = {}
    for item in items:
        date_str = item.date.strftime('%Y-%m-%d')
        if date_str not in schedule_data:
            schedule_data[date_str] = []
        schedule_data[date_str].append(item)
    
    context = {
        'schedule': schedule,
        'schedule_data': schedule_data,
        'view_type': view_type,
        'start_date': start_date,
        'end_date': end_date,
    }
    
    if is_admin(request.user):
        return render(request, 'admin/schedule_detail.html', context)
    else:
        return render(request, 'student/schedule_detail.html', context)


@login_required
@user_passes_test(is_admin)
def schedule_publish(request, schedule_id):
    """发布/取消发布值班表"""
    schedule = get_object_or_404(Schedule, id=schedule_id)
    if request.method == 'POST':
        schedule.is_published = not schedule.is_published
        schedule.save()
        status = '发布' if schedule.is_published else '取消发布'
        messages.success(request, f'值班表已{status}！')
        return redirect('schedule_detail', schedule_id=schedule.id)
    return redirect('schedule_list')


@login_required
@user_passes_test(is_admin)
def schedule_get_items(request, schedule_id):
    """获取某天的排班项（API）"""
    date_str = request.GET.get('date')
    if not date_str:
        return JsonResponse({'error': '缺少日期参数'}, status=400)
    
    try:
        date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        return JsonResponse({'error': '日期格式错误'}, status=400)
    
    schedule = get_object_or_404(Schedule, id=schedule_id)
    items = ScheduleItem.objects.filter(schedule=schedule, date=date).select_related('member', 'task')
    
    items_data = []
    for item in items:
        items_data.append({
            'id': item.id,
            'member_name': item.member.name,
            'task_name': item.task.name,
            'task_id': item.task.id,
        })
    
    return JsonResponse({'items': items_data})


@login_required
@user_passes_test(is_admin)
def schedule_swap(request, schedule_id):
    """换班"""
    if request.method == 'POST':
        item1_id = request.POST.get('item1_id')
        item2_id = request.POST.get('item2_id')
        
        if not item1_id or not item2_id:
            messages.error(request, '请选择要交换的两个任务！')
            return redirect('schedule_detail', schedule_id=schedule_id)
        
        if item1_id == item2_id:
            messages.error(request, '不能选择同一个任务进行交换！')
            return redirect('schedule_detail', schedule_id=schedule_id)
        
        item1 = get_object_or_404(ScheduleItem, id=item1_id, schedule_id=schedule_id)
        item2 = get_object_or_404(ScheduleItem, id=item2_id, schedule_id=schedule_id)
        
        # 交换任务
        task1 = item1.task
        item1.task = item2.task
        item2.task = task1
        
        # 标记为换班
        item1.is_swapped = True
        item2.is_swapped = True
        item1.swapped_with = item2
        item2.swapped_with = item1
        
        item1.save()
        item2.save()
        
        messages.success(request, f'换班成功！{item1.member.name} 和 {item2.member.name} 的任务已交换。')
        return redirect('schedule_detail', schedule_id=schedule_id)
    
    return redirect('schedule_list')


@login_required
@user_passes_test(is_admin)
def task_list(request):
    """任务类型列表"""
    tasks = Task.objects.filter(is_active=True)
    return render(request, 'admin/task_list.html', {'tasks': tasks})


@login_required
@user_passes_test(is_admin)
def task_add(request):
    """添加任务类型"""
    if request.method == 'POST':
        name = request.POST.get('name')
        description = request.POST.get('description', '')
        
        if Task.objects.filter(name=name).exists():
            messages.error(request, '任务名称已存在！')
            return redirect('task_add')
        
        Task.objects.create(name=name, description=description)
        messages.success(request, f'任务 {name} 添加成功！')
        return redirect('task_list')
    
    return render(request, 'admin/task_add.html')


@login_required
@user_passes_test(is_admin)
def task_delete(request, task_id):
    """删除任务类型"""
    task = get_object_or_404(Task, id=task_id)
    if request.method == 'POST':
        task.is_active = False
        task.save()
        messages.success(request, f'任务 {task.name} 已删除')
        return redirect('task_list')
    return render(request, 'admin/task_delete.html', {'task': task})


@login_required
def student_dashboard(request):
    """学生仪表盘"""
    # 获取已发布的值班表
    schedules = Schedule.objects.filter(is_published=True).order_by('-created_at')
    
    # 获取当前用户的任务
    try:
        member = request.user.member
        my_items = ScheduleItem.objects.filter(
            member=member,
            schedule__is_published=True,
            date__gte=timezone.now().date()
        ).select_related('schedule', 'task').order_by('date')[:10]
    except:
        my_items = []
    
    context = {
        'schedules': schedules,
        'my_items': my_items,
    }
    return render(request, 'student/dashboard.html', context)

