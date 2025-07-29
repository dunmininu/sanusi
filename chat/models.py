import uuid
from django.db import models
from django.contrib.postgres.fields import ArrayField
from sanusi_backend.classes.base_model import BaseModel
import secrets

# from business.models import Business


# class ActiveManager(models.Manager):
#     def get_queryset(self):
#         return super().get_queryset().filter(is_deleted=False)

def generate_verify_token():
    return secrets.token_urlsafe(32)

class ChatStatus(models.TextChoices):
    ACTIVE = ("active", "all active chats")
    RESOLVED = ("resolved", "all resolved chats")

class MetaMessageDirection(models.TextChoices):
   INCOMING = ('incoming', 'Incoming')
   OUTGOING = ('outgoing', 'Outgoing')
class MetaMessageStatus(models.TextChoices):
    PENDING = ('pending', 'Pending')
    SENT = ('sent', 'sent')
    DELIVERED =('delivered', 'Delivered')
    FAILED = ('failed', 'Failed')

class MetaMessagePlatform(models.TextChoices):
    FACEBOOK = ('facebook', 'Facebook')
    INSTAGRAM = ('instagram', 'Instagram')
    WHATSAPP =('whatsapp', 'Whatsapp')
class ChannelChoices(models.TextChoices):
    EMAIL = ("email", "Email address")
    CHAT = ("chat", "Sanusi Chat Channel")
    WHATSAPP = ("whatsapp", "Business Whatsapp channel")
    FACEBOOK = ("facebook", "Business facebook channel")
    TELEGRAM = ("telegram", "Business Telegram channel")
    TWITTER = ("twitter", "Business Twitter channel")

class PlatformChoices(models.TextChoices):
    INSTAGRAM = "INSTAGRAM", "Instagram"
    FACEBOOK = "FACEBOOK", "Facebook"
    WHATSAPP = "WHATSAPP", "WhatsApp"
    TELEGRAM = "TELEGRAM", "Telegram"
    X_TWITTER = "X", "X (Twitter)"
    TIKTOK = "TIKTOK", "TikTok"
    SHOP = "SHOP", "Shop"


class Customer(BaseModel):
    # Unique identifier for the subscription
    # customer_id = models.UUIDField(
    #     default=uuid.uuid4, unique=True, db_index=True, primary_key=True
    # )
    business = models.ForeignKey(
        "business.Business",
        on_delete=models.CASCADE,
        related_name="customer",
    )
    name = models.CharField(max_length=256)
    email = models.EmailField(null=True, blank=True)
    phone_number = models.CharField(max_length=20, null=True, blank=True)
    platform = models.CharField(
        max_length=256,
        null=True,
        blank=True,
        choices=PlatformChoices.choices,
    )
    identifier = models.CharField(max_length=256, null=True, blank=True, unique=True)

    def generate_identifier(self):
        name = self.name.replace(" ", "")
        identifier = name + "_" + str(uuid.uuid4().hex[:8])
        self.identifier = identifier
        self.save()
        return identifier

    def __str__(self):
        return self.name


class Chat(BaseModel):
    # id = models.UUIDField(
    #     default=uuid.uuid4, unique=True, db_index=True, primary_key=True
    # )

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="customer_chats",
    )
    agent = models.CharField(max_length=52, null=True, blank=True)
    identifier = models.CharField(
        max_length=72,
        null=True,
        blank=True,
    )
    start_time = models.DateTimeField(auto_now_add=True)
    end_time = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        choices=ChatStatus.choices,
        default=ChatStatus.ACTIVE,
    )
    channel = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        choices=ChannelChoices.choices,
        default=ChannelChoices.CHAT,
    )
    read = models.BooleanField(default=False)
    is_auto_response = models.BooleanField(default=False)
    sentiment = models.CharField(max_length=52, default="")
    keyword = models.CharField(max_length=256, default="")
    escalated = models.BooleanField(default=False)
    department = models.CharField(max_length=256, default="")
    chat_session = ArrayField(models.CharField(max_length=200), blank=True, null=True)

    def generate_identifier(self):
        name = self.customer.name.replace(" ", "")
        identifier = name + "_" + str(uuid.uuid4().hex[:8])
        self.identifier = identifier
        self.save()


class SENDER_CHOICES(models.TextChoices):
    CUSTOMER = ("customer", "a person that initiates the chat")
    AGENT = ("agent", "a person that reponds to the initiated chat")


class Message(BaseModel):
    # id = models.UUIDField(
    #     default=uuid.uuid4, unique=True, db_index=True, primary_key=True
    # )

    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name="messages")
    sender = models.CharField(
        max_length=256,
        choices=SENDER_CHOICES.choices,
        default=SENDER_CHOICES.CUSTOMER,
    )
    sanusi_response = models.TextField(null=True, blank=True)
    content = models.TextField()
    sent_time = models.DateTimeField(auto_now_add=True)
    is_multimedia = models.BooleanField(default=False)
    multimedia_url = models.URLField(blank=True, null=True)


class FacebookPage(BaseModel):
    business = models.ForeignKey(
        "business.Business",
        on_delete=models.CASCADE,
        related_name="facebook_accounts",
    )
    page_id = models.CharField(max_length=100, unique=True, db_index=True)
    name = models.CharField(max_length=255, db_index=True)
    access_token = models.TextField()
    facebook_verify_token = models.CharField(
        max_length=500, 
        unique=True, 
        db_index=True,
        default=generate_verify_token,

    )


class WhatsAppNumber(BaseModel):
    business = models.ForeignKey(
        "business.Business",
        on_delete=models.CASCADE,
        related_name="whatsapp_accounts",
    )
    number_id = models.CharField(max_length=100, unique=True, db_index=True)
    phone_number = models.CharField(max_length=20, db_index=True)
    name = models.CharField(max_length=255)
    access_token = models.TextField()
    whatsapp_verify_token = models.CharField(
        max_length=500, 
        unique=True, 
        db_index=True,
        default=generate_verify_token,

    )


class InstagramAccount(BaseModel):
    business = models.ForeignKey(
        "business.Business",
        on_delete=models.CASCADE,
        related_name="instagram_accounts",
    )
    ig_id = models.CharField(max_length=100, unique=True, db_index=True)
    username = models.CharField(max_length=255, db_index=True)
    access_token = models.TextField()
    instagram_verify_token = models.CharField(
        max_length=500, 
        unique=True, 
        db_index=True,
        default=generate_verify_token,

    )


class BaseMessage(BaseModel):
    message_id = models.CharField(max_length=255, unique=True)  # Idempotency key
    sender_id = models.CharField(max_length=255)
    recipient_id = models.CharField(max_length=255)
    direction = models.CharField(max_length=100, blank=True, null=True, choices=MetaMessageDirection.choices)
    text = models.TextField(blank=True)
    media_url = models.URLField(blank=True, null=True)
    status = models.CharField(max_length=100, choices=MetaMessageStatus.choices, default=MetaMessageStatus.PENDING)
    timestamp = models.DateTimeField()
    platform = models.CharField(max_length=100, blank=True, null=True, choices=MetaMessagePlatform.choices)

    class Meta:
        abstract = True


class FacebookMessage(BaseMessage):
    page = models.ForeignKey(FacebookPage, on_delete=models.CASCADE, related_name='messages')


class WhatsAppMessage(BaseMessage):
    number = models.ForeignKey(WhatsAppNumber, on_delete=models.CASCADE, related_name='messages')


class InstagramMessage(BaseMessage):
    account = models.ForeignKey(InstagramAccount, on_delete=models.CASCADE, related_name='messages')

# class FacebookPage(BaseModel):
#     """Represents a connected Facebook Page, optionally linked to an Instagram business account."""
#     business = models.ForeignKey(
#         "business.Business",
#         on_delete=models.CASCADE,
#         related_name="facebook_pages",
#     )

#      # Optional FB fields
#     page_id = models.CharField(max_length=128, unique=True, blank=True, null=True)  # FB Page ID
#     page_name = models.CharField(max_length=255, blank=True, null=True)  # FB Page Name
    
#     access_token = models.TextField()

#     # Optional Instagram fields
#     instagram_id = models.CharField(max_length=128, unique=True, blank=True, null=True)  # IG Business Account ID
#     instagram_username = models.CharField(max_length=255, blank=True, null=True)


#     def __str__(self):
#         return self.page_name

# class FacebookMessage(BaseModel):
#     DIRECTION_CHOICES = (
#         ("incoming", "Incoming"),
#         ("outgoing", "Outgoing"),
#     )

#     SOURCE_CHOICES = (
#         ("facebook", "Facebook Messenger"),
#         ("instagram", "Instagram DM"),
#     )

#     page = models.ForeignKey(FacebookPage, on_delete=models.CASCADE, related_name="messages")

#     message_id = models.CharField(max_length=255, unique=True)
#     sender_id = models.CharField(max_length=128)       # user or page sending the message
#     recipient_id = models.CharField(max_length=128)    # recipient user or page ID
#     text = models.TextField(blank=True, null=True)

#     direction = models.CharField(max_length=10, choices=DIRECTION_CHOICES)
#     source = models.CharField(max_length=20, choices=SOURCE_CHOICES)

#     timestamp = models.DateTimeField()  # from Facebook webhook timestamp

#     def __str__(self):
#         return f"{self.source} {self.direction} message: {self.text[:30]}"


# All IG DMs
# FacebookMessage.objects.filter(source="instagram")

# All messages for a page
# FacebookPage.objects.get(page_id=...).messages.all()
