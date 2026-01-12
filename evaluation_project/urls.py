from django.contrib import admin
from django.urls import path
from core import views 

urlpatterns = [
    path('admin/', admin.site.urls),
    
    path('', views.login_view, name='login'),
    
    path('organizer/dashboard/', views.organizer_dashboard, name='organizer_dashboard'),
    path('organizer/conference/create/', views.create_conference, name='create_conference'),
    path('organizer/conference/<int:conference_id>/edit/', views.edit_conference, name='edit_conference'),
    path('organizer/conference/<int:conference_id>/delete/', views.delete_conference, name='delete_conference'),
    path('organizer/conference/<int:conference_id>/reviewers/', views.configure_reviewers, name='configure_reviewers'),
    path('organizer/conference/<int:conference_id>/monitor/', views.monitor_conference, name='monitor_conference'),

    path('organizer/conference/<int:conference_id>/presentations/', views.presentations_management, name='presentations_management'),
    path('organizer/conference/<int:conference_id>/assignments/', views.assignment_matrix, name='assignment_matrix'),
    
    path('organizer/criteria/', views.criteria_management, name='criteria_management'),
    path('organizer/criteria/create/', views.create_criteria, name='create_criteria'),
    path('organizer/criteria/<int:criteria_id>/edit/', views.edit_criteria, name='edit_criteria'),
    path('organizer/criteria/<int:criteria_id>/delete/', views.delete_criteria, name='delete_criteria'),
    path('organizer/criteria/<int:criteria_id>/assign-judges/', views.assign_judges_to_criteria, name='assign_judges_to_criteria'),
    path('organizer/judges/create/', views.create_judge, name='create_judge'),

    path('organizer/conference/<int:conference_id>/assign-criteria/', views.assign_criteria, name='assign_criteria'),
    path('organizer/judges/create/', views.create_judge, name='create_judge'),

    path('judge/dashboard/', views.judge_dashboard, name='judge_dashboard'),
    path('student/results/', views.student_dashboard, name='student_results'),
    path('organizer/judges/', views.manage_judges, name='manage_judges'),
     path('organizer/judges/<int:judge_id>/delete/', views.delete_judge, name='delete_judge'),

    path('logout/', views.logout_view, name='logout'),
]