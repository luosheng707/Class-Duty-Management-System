from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, Member, Task, Schedule, ScheduleItem


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username', 'email', 'role', 'phone', 'is_active', 'created_at']
    list_filter = ['role', 'is_active', 'is_staff', 'is_superuser']
    fieldsets = BaseUserAdmin.fieldsets + (
        ('扩展信息', {'fields': ('role', 'phone')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('扩展信息', {'fields': ('role', 'phone', 'email')}),
    )


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ['name', 'student_id', 'user', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'student_id', 'user__username']
    raw_id_fields = ['user']


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ['name', 'description', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'description']


class ScheduleItemInline(admin.TabularInline):
    model = ScheduleItem
    extra = 0
    fields = ['date', 'member', 'task', 'is_swapped', 'notes']
    raw_id_fields = ['member', 'task']


@admin.register(Schedule)
class ScheduleAdmin(admin.ModelAdmin):
    list_display = ['title', 'period_type', 'start_date', 'end_date', 'cycle_days', 'is_published', 'created_at']
    list_filter = ['period_type', 'is_published', 'created_at']
    search_fields = ['title']
    inlines = [ScheduleItemInline]
    readonly_fields = ['created_at', 'updated_at']
    fieldsets = (
        ('基本信息', {
            'fields': ('title', 'period_type', 'start_date', 'end_date', 'cycle_days', 'is_published')
        }),
        ('其他信息', {
            'fields': ('created_by', 'created_at', 'updated_at')
        }),
    )


@admin.register(ScheduleItem)
class ScheduleItemAdmin(admin.ModelAdmin):
    list_display = ['schedule', 'date', 'member', 'task', 'is_swapped', 'created_at']
    list_filter = ['schedule', 'date', 'is_swapped', 'created_at']
    search_fields = ['member__name', 'task__name']
    raw_id_fields = ['schedule', 'member', 'task', 'swapped_with']
    date_hierarchy = 'date'

