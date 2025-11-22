from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Profile, Election, Candidate, Vote


# -------- User Serializer --------
class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email',
                  'first_name', 'last_name', 'is_staff']


# -------- Profile Serializer --------
class ProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = Profile
        fields = [
            'id', 'user', 'role', 'phone_number', 'date_of_birth',
            'address', 'profile_picture', 'voter_id', 'location',
            'is_verified', 'created_at'
        ]


# -------- Register Serializer --------
class RegisterSerializer(serializers.ModelSerializer):
    password2 = serializers.CharField(write_only=True)
    role = serializers.CharField(write_only=True)  # admin / voter

    class Meta:
        model = User
        fields = [
            'username', 'email', 'password', 'password2',
            'first_name', 'last_name', 'role'
        ]
        extra_kwargs = {
            'password': {'write_only': True}
        }

    def validate(self, data):
        if data['password'] != data['password2']:
            raise serializers.ValidationError(
                {"password": "Passwords must match."}
            )
        return data

    def create(self, validated_data):
        # extract role
        role = validated_data.pop("role", "voter")

        validated_data.pop("password2", None)
        password = validated_data.pop("password")

        # create user
        user = User(**validated_data)
        user.set_password(password)
        user.save()

        # create profile with role
        Profile.objects.create(
            user=user,
            role=role
        )

        return user


# -------- Candidate Serializer --------
class CandidateSerializer(serializers.ModelSerializer):
    election_title = serializers.CharField(
        source='election.title', read_only=True)

    class Meta:
        model = Candidate
        fields = [
            'id', 'election', 'election_title', 'name', 'party',
            'location', 'symbol', 'bio', 'manifesto',
            'vote_count', 'created_at'
        ]


# -------- Election Serializer --------
class ElectionSerializer(serializers.ModelSerializer):
    candidates = CandidateSerializer(many=True, read_only=True)
    candidate_count = serializers.SerializerMethodField()
    created_by_username = serializers.CharField(
        source='created_by.username', read_only=True
    )

    class Meta:
        model = Election
        fields = [
            'id', 'title', 'description', 'start_date', 'end_date',
            'allowed_locations', 'is_active', 'created_by',
            'created_by_username', 'candidates', 'candidate_count',
            'created_at', 'updated_at'
        ]

    def get_candidate_count(self, obj):
        return obj.candidates.count()


# -------- Vote Serializer --------
class VoteSerializer(serializers.ModelSerializer):
    voter = ProfileSerializer(read_only=True)
    candidate = CandidateSerializer(read_only=True)
    election = ElectionSerializer(read_only=True)

    class Meta:
        model = Vote
        fields = ['id', 'voter', 'election', 'candidate', 'voted_at']
