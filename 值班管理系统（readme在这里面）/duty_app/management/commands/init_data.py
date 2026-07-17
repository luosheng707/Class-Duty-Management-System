"""
初始化数据命令
用于创建默认任务类型和示例数据
"""
from django.core.management.base import BaseCommand
from duty_app.models import Task, User, Member


class Command(BaseCommand):
    help = '初始化系统数据：创建默认任务类型'

    def handle(self, *args, **options):
        # 创建默认任务类型
        default_tasks = [
            {'name': '扫地', 'description': '清扫教室地面'},
            {'name': '擦黑板', 'description': '擦拭黑板并清理粉笔灰'},
            {'name': '拖地', 'description': '拖洗教室地面'},
            {'name': '清理垃圾', 'description': '清理教室垃圾桶'},
            {'name': '整理桌椅', 'description': '整理教室桌椅摆放'},
        ]
        
        created_count = 0
        for task_data in default_tasks:
            task, created = Task.objects.get_or_create(
                name=task_data['name'],
                defaults={'description': task_data['description']}
            )
            if created:
                created_count += 1
                self.stdout.write(self.style.SUCCESS(f'创建任务: {task.name}'))
            else:
                self.stdout.write(self.style.WARNING(f'任务已存在: {task.name}'))
        
        self.stdout.write(self.style.SUCCESS(f'\n成功创建 {created_count} 个任务类型'))
        
        # 检查是否有管理员账号
        admin_user = User.objects.filter(role='admin').first()
        if not admin_user:
            self.stdout.write(self.style.WARNING('\n未找到管理员账号，请使用以下命令创建：'))
            self.stdout.write(self.style.WARNING('python manage.py createsuperuser'))
            self.stdout.write(self.style.WARNING('然后登录Django Admin后台，将用户角色设置为"管理员"'))

