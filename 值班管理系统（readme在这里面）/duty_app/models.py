from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator


class User(AbstractUser):
    """用户模型"""
    ROLE_CHOICES = [
        ('admin', '管理员'),
        ('student', '学生'),
    ]
    role = models.CharField('角色', max_length=10, choices=ROLE_CHOICES, default='student')
    phone = models.CharField('手机号', max_length=11, blank=True, null=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '用户'
        verbose_name_plural = '用户'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

    def is_admin(self):
        return self.role == 'admin'


class Member(models.Model):
    """班级成员"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='member', verbose_name='用户')
    name = models.CharField('姓名', max_length=50)
    student_id = models.CharField('学号', max_length=20, unique=True, blank=True, null=True)
    is_active = models.BooleanField('是否激活', default=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '班级成员'
        verbose_name_plural = '班级成员'
        ordering = ['student_id', 'name']

    def __str__(self):
        return f"{self.name} ({self.student_id})"


class Task(models.Model):
    """任务类型"""
    name = models.CharField('任务名称', max_length=50, unique=True)
    description = models.TextField('任务描述', blank=True, null=True)
    is_active = models.BooleanField('是否激活', default=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '任务类型'
        verbose_name_plural = '任务类型'
        ordering = ['name']

    def __str__(self):
        return self.name


class Schedule(models.Model):
    """值班表"""
    PERIOD_CHOICES = [
        ('week', '周视图'),
        ('month', '月视图'),
    ]
    
    title = models.CharField('标题', max_length=100)
    period_type = models.CharField('周期类型', max_length=10, choices=PERIOD_CHOICES, default='week')
    start_date = models.DateField('开始日期')
    end_date = models.DateField('结束日期')
    cycle_days = models.IntegerField('循环天数', default=7, validators=[MinValueValidator(1)], 
                                     help_text='例如：7表示每7天循环一次')
    is_published = models.BooleanField('是否发布', default=False, help_text='只有发布后学生才能查看')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_schedules', verbose_name='创建人')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '值班表'
        verbose_name_plural = '值班表'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.get_period_type_display()})"


class ScheduleItem(models.Model):
    """值班表项（某天某学生的任务分配）"""
    schedule = models.ForeignKey(Schedule, on_delete=models.CASCADE, related_name='items', verbose_name='值班表')
    date = models.DateField('日期')
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='schedule_items', verbose_name='成员')
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='schedule_items', verbose_name='任务')
    is_swapped = models.BooleanField('是否换班', default=False)
    swapped_with = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, 
                                     related_name='swapped_from', verbose_name='换班对象')
    notes = models.TextField('备注', blank=True, null=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '值班表项'
        verbose_name_plural = '值班表项'
        ordering = ['date', 'task']
        unique_together = ['schedule', 'date', 'member']  # 每个成员每天只能有一个任务

    def __str__(self):
        return f"{self.date} - {self.member.name} - {self.task.name}"

