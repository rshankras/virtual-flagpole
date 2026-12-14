from django.urls import path

from . import views

app_name = "flagpole"

urlpatterns = [
    path("", views.home, name="home"),
    path("guide/", views.guide, name="guide"),
    path("e/<slug:slug>/", views.flagpole, name="flagpole"),
    path("e/<slug:slug>/display/", views.display, name="display"),
    path("e/<slug:slug>/current/", views.current, name="current"),
    # No login in the demo: the officer panel is just a separate address.
    path("e/<slug:slug>/officer/", views.officer, name="officer"),
    path("e/<slug:slug>/officer/hoist/<str:code>/", views.confirm_hoist, name="confirm_hoist"),
    path("e/<slug:slug>/officer/lower/<int:hoist_id>/", views.confirm_lower, name="confirm_lower"),
    path("e/<slug:slug>/officer/undo/<int:hoist_id>/", views.undo, name="undo"),
    # For the iPhone app.
    path("api/e/<slug:slug>/", views.api_state, name="api_state"),
    path("api/e/<slug:slug>/activity-token/", views.api_activity_token, name="api_activity_token"),
]
