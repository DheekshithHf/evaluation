# review_core/admin.py

from django.contrib import admin

#FOR VERSION 2 
# from django.utils.html import format_html
# from .models import ReviewRequest, RoleDefinition, AssignmentDefinition


# @admin.register(RoleDefinition)
# class RoleDefinitionAdmin(admin.ModelAdmin):
#     list_display = ['name', 'display_name', 'is_active', 'usage_count', 'updated_at']
#     list_filter = ['is_active', 'created_at']
#     search_fields = ['name', 'display_name', 'content']
#     readonly_fields = ['created_at', 'updated_at']
    
#     fieldsets = (
#         ('Basic Information', {
#             'fields': ('name', 'display_name', 'is_active')
#         }),
#         ('Role Criteria', {
#             'fields': ('content',),
#             'description': 'Define the evaluation criteria for this role (global_rules).'
#         }),
#         ('Metadata', {
#             'fields': ('created_at', 'updated_at'),
#             'classes': ('collapse',)
#         }),
#     )
    
#     def usage_count(self, obj):
#         count = obj.reviews.count()
#         return format_html('<b>{}</b> reviews', count)
#     usage_count.short_description = 'Usage'


# @admin.register(AssignmentDefinition)
# class AssignmentDefinitionAdmin(admin.ModelAdmin):
#     list_display = ['name', 'display_name', 'is_active', 'usage_count', 'updated_at']
#     list_filter = ['is_active', 'created_at']
#     search_fields = ['name', 'display_name', 'content']
#     readonly_fields = ['created_at', 'updated_at']
    
#     fieldsets = (
#         ('Basic Information', {
#             'fields': ('name', 'display_name', 'is_active')
#         }),
#         ('Assignment Context', {
#             'fields': ('content',),
#             'description': 'Define the assignment description and context.'
#         }),
#         ('Metadata', {
#             'fields': ('created_at', 'updated_at'),
#             'classes': ('collapse',)
#         }),
#     )
    
#     def usage_count(self, obj):
#         count = obj.reviews.count()
#         return format_html('<b>{}</b> reviews', count)
#     usage_count.short_description = 'Usage'


# @admin.register(ReviewRequest)
# class ReviewRequestAdmin(admin.ModelAdmin):
#     list_display = ['id', 'repo_url', 'role', 'assignment', 'status', 'score', 'created_at']
#     list_filter = ['status', 'role', 'assignment', 'created_at']
#     search_fields = ['repo_url']
#     readonly_fields = ['created_at', 'score', 'report_content']
    
#     fieldsets = (
#         ('Request Details', {
#             'fields': ('repo_url', 'role', 'assignment')
#         }),
#         ('Results', {
#             'fields': ('status', 'score', 'report_content'),
#             'classes': ('collapse',)
#         }),
#         ('Metadata', {
#             'fields': ('created_at',),
#         }),
#     )
    
#     def has_add_permission(self, request):
#         return False  # Reviews are created via API only