from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import UserViewSet, ElectionViewSet, CandidateViewSet

router = DefaultRouter()
router.register('user', UserViewSet, basename='user')
router.register('elections', ElectionViewSet, basename='elections')
router.register('candidates', CandidateViewSet, basename='candidates')

urlpatterns = [
    path('', include(router.urls)),
]
