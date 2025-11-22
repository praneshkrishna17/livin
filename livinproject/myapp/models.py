from django.db import models
from django.contrib.auth.models import User

# ================= PROFILE =================
class Profile(models.Model):
    ROLE_CHOICES = [
        ("voter", "Voter"),
        ("admin", "Admin"),
        ("election_commission", "Election Commission"),
        ("candidate", "Candidate"),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE)

    # ---------- ROLE FIELD (Corrected) ----------
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default="voter"
    )

    voter_id = models.CharField(max_length=50, null=True, blank=True)
    profile_picture = models.ImageField(upload_to='profiles/', blank=True, null=True)
    phone_number = models.CharField(max_length=15, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)

    # Simple location field (e.g., "Chennai")
    location = models.CharField(max_length=100, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_verified = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username}'s Profile"


# ================= ELECTION =================
class Election(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()

    # Comma-separated locations allowed to vote
    allowed_locations = models.CharField(
        max_length=500,
        blank=True,
        help_text="Comma-separated locations allowed to vote"
    )

    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="created_elections"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def allowed_locations_list(self):
        if not self.allowed_locations:
            return []
        return [loc.strip().lower() for loc in self.allowed_locations.split(",")]

    def __str__(self):
        return self.title


# ================= CANDIDATE =================
class Candidate(models.Model):
    election = models.ForeignKey(Election, on_delete=models.CASCADE, related_name='candidates')
    name = models.CharField(max_length=100)
    party = models.CharField(max_length=100, blank=True)

    # Candidate’s contesting area
    location = models.CharField(max_length=100, blank=True, null=True)

    symbol = models.CharField(max_length=255, blank=True)  # Can be URL or image name
    bio = models.TextField(blank=True)
    manifesto = models.TextField(blank=True)
    vote_count = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('election', 'name')

    def __str__(self):
        return f"{self.name} ({self.election.title})"


# ================= VOTE =================
class Vote(models.Model):
    voter = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='votes')
    election = models.ForeignKey(Election, on_delete=models.CASCADE, related_name='votes')
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name='received_votes')

    voted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('voter', 'election')  # Prevent multiple votes in same election

    def __str__(self):
        return f"{self.voter.user.username} voted for {self.candidate.name} in {self.election.title}"
