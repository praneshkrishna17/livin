from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser
from rest_framework_simplejwt.tokens import RefreshToken
from django.shortcuts import get_object_or_404
from django.db import transaction

from django.contrib.auth import authenticate
from django.contrib.auth.models import User

from .models import Profile, Election, Candidate, Vote
from .serializers import (
    UserSerializer, ProfileSerializer, RegisterSerializer,
    ElectionSerializer, CandidateSerializer, VoteSerializer
)


# ---------------- Helper to Create JWT Tokens ----------------
def get_tokens_for_user(user):
    refresh = RefreshToken.for_user(user)
    return {
        "refresh": str(refresh),
        "access": str(refresh.access_token),
    }


# ---------------- User ViewSet ----------------
class UserViewSet(viewsets.ViewSet):
    """
    Available Actions:
    - register (anyone)
    - login (anyone)
    - profile (authenticated)
    - update_profile (authenticated)
    - create_voter (admin only)
    """

    @action(detail=False, methods=['post'], permission_classes=[AllowAny])
    def register(self, request):
        """ Register new user (admin or voter) """
        serializer = RegisterSerializer(data=request.data)

        if serializer.is_valid():
            user = serializer.save()
            # ensure profile exists
            profile = getattr(user, "profile", None)
            if profile is None:
                # If RegisterSerializer didn't create profile, create it
                Profile.objects.create(user=user)
                profile = user.profile

            # Save role to profile if provided, default to voter
            role = request.data.get("role", "voter").lower()
            profile.role = role
            profile.save()

            tokens = get_tokens_for_user(user)
            return Response({
                "message": f"{role.capitalize()} registered successfully",
                "user": UserSerializer(user).data,
                "role": role,
                "tokens": tokens
            }, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'], permission_classes=[AllowAny])
    def login(self, request):
        """ Login & return JWT + role """
        username = request.data.get("username")
        password = request.data.get("password")

        user = authenticate(username=username, password=password)
        if not user:
            return Response({"error": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED)

        tokens = get_tokens_for_user(user)
        role = getattr(user.profile, "role", "voter") if hasattr(user, "profile") else "voter"
        return Response({
            "message": "Login successful",
            "user": UserSerializer(user).data,
            "role": role,
            "tokens": tokens
        }, status=status.HTTP_200_OK)

    @action(detail=False, methods=['post'], permission_classes=[IsAdminUser])
    def create_voter(self, request):
        """ Admin creates a voter """
        data = request.data.copy()
        data["role"] = "voter"  # Force voter role

        serializer = RegisterSerializer(data=data)

        if serializer.is_valid():
            user = serializer.save()
            # ensure profile exists
            profile = getattr(user, "profile", None)
            if profile is None:
                Profile.objects.create(user=user)
                profile = user.profile

            # optional location
            location = data.get("location")
            if location:
                profile.location = location
                profile.save()

            return Response({
                "message": "Voter created successfully",
                "user": UserSerializer(user).data,
                "role": profile.role
            }, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def profile(self, request):
        profile = request.user.profile
        return Response(ProfileSerializer(profile).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=['put', 'patch'], permission_classes=[IsAuthenticated])
    def update_profile(self, request):
        profile = request.user.profile
        serializer = ProfileSerializer(profile, data=request.data, partial=True)

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ---------------- Election ViewSet ----------------
class ElectionViewSet(viewsets.ModelViewSet):
    queryset = Election.objects.all()
    serializer_class = ElectionSerializer

    def get_permissions(self):
        # write actions restricted to admin
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        # vote and results require auth (results will be guarded by end_date)
        if self.action in ['vote', 'results']:
            return [IsAuthenticated()]
        # list & retrieve require auth (you can change to AllowAny if desired)
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        # Save who created this election (admin)
        serializer.save(created_by=self.request.user)

    def get_queryset(self):
        qs = super().get_queryset()

        # Default: when listing, show only active elections
        if self.action == 'list':
            qs = qs.filter(is_active=True)

            # If user is authenticated and not admin, filter by user's location (if set)
            user = getattr(self.request, 'user', None)
            if user and user.is_authenticated and not user.is_staff:
                profile = getattr(user, 'profile', None)
                if profile:
                    loc = (profile.location or "").strip().lower()
                    if loc:
                        # allowed_locations is comma-separated; use low-level __icontains for simplicity
                        # better would be tokenized check in DB or annotate, but this works for demo.
                        qs = qs.filter(allowed_locations__icontains=loc)

        return qs

    @action(detail=True, methods=['post'], url_path='vote', permission_classes=[IsAuthenticated])
    def vote(self, request, pk=None):
        """Vote for a candidate in this election."""
        election = self.get_object()
        profile = getattr(request.user, 'profile', None)
        if profile is None:
            return Response({"error": "Profile not found"}, status=status.HTTP_400_BAD_REQUEST)

        # location eligibility
        user_loc = (profile.location or "").strip().lower()
        allowed_locations = election.allowed_locations_list()
        if allowed_locations and user_loc not in allowed_locations:
            return Response({"error": "You cannot vote in this election (location mismatch)."},
                            status=status.HTTP_403_FORBIDDEN)

        if not election.is_active:
            return Response({"error": "Election is not active"}, status=status.HTTP_400_BAD_REQUEST)

        candidate_id = request.data.get("candidate_id")
        if not candidate_id:
            return Response({"candidate_id": ["This field is required."]}, status=status.HTTP_400_BAD_REQUEST)

        candidate = get_object_or_404(Candidate, pk=candidate_id)

        if candidate.election_id != election.id:
            return Response({"error": "Candidate does not belong to this election"}, status=status.HTTP_400_BAD_REQUEST)

        # enforce one vote per election per voter
        if Vote.objects.filter(voter=profile, election=election).exists():
            return Response({"error": "You already voted in this election"}, status=status.HTTP_400_BAD_REQUEST)

        # create vote and increment count atomically
        with transaction.atomic():
            vote = Vote.objects.create(voter=profile, election=election, candidate=candidate)
            candidate.vote_count = candidate.vote_count + 1
            candidate.save(update_fields=['vote_count'])

        return Response({
            "message": "Vote recorded successfully",
            "vote": VoteSerializer(vote).data
        }, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get'], url_path='results', permission_classes=[IsAuthenticated])
    def results(self, request, pk=None):
        """Return winner, runner-up and difference after end_date (admin can view anytime)."""
        election = self.get_object()

        from django.utils import timezone
        now = timezone.now()

        # Results allowed only after end_date unless the user is staff/creator
        if now < election.end_date and not (request.user.is_staff or election.created_by == request.user):
            return Response({"error": "Results not available yet"}, status=status.HTTP_403_FORBIDDEN)

        candidates = election.candidates.all().order_by('-vote_count')
        if not candidates.exists():
            return Response({"message": "No candidates found"}, status=status.HTTP_200_OK)

        winner = candidates[0]
        runner_up = candidates[1] if candidates.count() > 1 else None
        difference = winner.vote_count - (runner_up.vote_count if runner_up else 0)

        return Response({
            "winner": CandidateSerializer(winner).data,
            "runner_up": CandidateSerializer(runner_up).data if runner_up else None,
            "winner_votes": winner.vote_count,
            "runner_up_votes": runner_up.vote_count if runner_up else 0,
            "difference": difference
        }, status=status.HTTP_200_OK)


# ---------------- Candidate ViewSet ----------------
class CandidateViewSet(viewsets.ModelViewSet):
    queryset = Candidate.objects.all()
    serializer_class = CandidateSerializer

    def get_permissions(self):
        # only admins can create/update/delete candidates
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()

        # Optionally filter by election via query param ?election=<id>
        election_id = self.request.query_params.get('election')
        if election_id:
            qs = qs.filter(election_id=election_id)

        # If user is authenticated and not admin, filter candidates by user's location
        user = getattr(self.request, 'user', None)
        if user and user.is_authenticated and not user.is_staff:
            profile = getattr(user, 'profile', None)
            if profile:
                loc = (profile.location or "").strip().lower()
                if loc:
                    qs = qs.filter(location__icontains=loc)

        return qs

    def perform_create(self, serializer):
        serializer.save()
