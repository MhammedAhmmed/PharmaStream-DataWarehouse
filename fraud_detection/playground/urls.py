from django.urls import path
from . import views
from .views import FlaggedEventListView, FlaggedEventDetailView, FlaggedEventReportView

# URLConf
urlpatterns = [
    # Use case 1: dashboard list
    path("flagged-events/",        FlaggedEventListView.as_view(),  name="flagged-event-list"),
    # Use case 2: click a warning → stream detail
    path("flagged-events/<int:pk>/", FlaggedEventDetailView.as_view(), name="flagged-event-detail"),
    path('flagged-events/report/', FlaggedEventReportView.as_view(), name='flagged-event-report'),
    path('review/', views.review_event),
]