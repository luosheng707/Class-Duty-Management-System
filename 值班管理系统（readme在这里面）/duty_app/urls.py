from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # 首页
    path('', views.index, name='index'),
    
    # 认证
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    
    # 管理员功能
    path('admin/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin/members/', views.member_list, name='member_list'),
    path('admin/members/add/', views.member_add, name='member_add'),
    path('admin/members/<int:member_id>/delete/', views.member_delete, name='member_delete'),
    
    path('admin/schedules/', views.schedule_list, name='schedule_list'),
    path('admin/schedules/create/', views.schedule_create, name='schedule_create'),
    path('admin/schedules/<int:schedule_id>/generate/', views.schedule_generate, name='schedule_generate'),
    path('admin/schedules/<int:schedule_id>/', views.schedule_detail, name='schedule_detail'),
    path('admin/schedules/<int:schedule_id>/publish/', views.schedule_publish, name='schedule_publish'),
    path('admin/schedules/<int:schedule_id>/items/', views.schedule_get_items, name='schedule_get_items'),
    path('admin/schedules/<int:schedule_id>/swap/', views.schedule_swap, name='schedule_swap'),
    
    path('admin/tasks/', views.task_list, name='task_list'),
    path('admin/tasks/add/', views.task_add, name='task_add'),
    path('admin/tasks/<int:task_id>/delete/', views.task_delete, name='task_delete'),
    
    # 学生功能
    path('student/dashboard/', views.student_dashboard, name='student_dashboard'),
    path('student/schedules/<int:schedule_id>/', views.schedule_detail, name='student_schedule_detail'),
]

