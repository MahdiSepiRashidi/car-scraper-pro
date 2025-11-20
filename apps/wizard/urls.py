from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.wizard import analysis_view

from .views import WizardViewSet

router = DefaultRouter(trailing_slash=False)
router.register(r"landing/wizard", WizardViewSet, basename="wizard")

urlpatterns = router.urls + [
    path("landing/search-analysis", analysis_view.SearchAnalysisView.as_view())
]
