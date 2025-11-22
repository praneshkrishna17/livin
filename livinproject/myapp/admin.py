from django.contrib import admin
from .models import Profile, Election, Candidate, Vote


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'voter_id', 'phone_number', 'is_verified', 'created_at')
    search_fields = ('user__username', 'voter_id', 'phone_number')
    list_filter = ('is_verified', 'created_at')


@admin.register(Election)
class ElectionAdmin(admin.ModelAdmin):
    list_display = ('title', 'start_date', 'end_date', 'created_at')
    search_fields = ('title',)
    ordering = ('-created_at',)


@admin.register(Candidate)
class CandidateAdmin(admin.ModelAdmin):
    list_display = ('name', 'party', 'election')
    search_fields = ('name', 'party', 'election__title')
    list_filter = ('election',)


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = ('voter', 'candidate', 'election', 'voted_at')
    search_fields = (
        'voter__user__username',
        'candidate__name',
        'election__title'
    )
    list_filter = ('voted_at', 'election')
