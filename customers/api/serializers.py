from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from customers.models import Customer, CustomerSegment, UploadedCSV

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email")


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(min_length=3, max_length=150)
    email = serializers.EmailField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True)

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("이미 사용 중인 아이디입니다.")
        return value

    def validate(self, data):
        if data["password"] != data["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "비밀번호가 일치하지 않습니다."})
        try:
            validate_password(data["password"])
        except Exception as e:
            raise serializers.ValidationError({"password": list(e.messages)})
        return data

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        email = validated_data.pop("email", "")
        user = User.objects.create_user(
            username=validated_data["username"],
            email=email,
            password=validated_data["password"],
        )
        return user


class UploadedCSVSerializer(serializers.ModelSerializer):
    rule_recommendations = serializers.SerializerMethodField()

    class Meta:
        model = UploadedCSV
        fields = (
            "id",
            "original_name",
            "uploaded_at",
            "recommendation",
            "column_meta",
            "is_active",
            "imported_rows",
            "imported_customers",
            "rule_recommendations",
        )

    def get_rule_recommendations(self, obj):
        return (obj.column_meta or {}).get("rule_recommendations", [])


class CustomerListSerializer(serializers.ModelSerializer):
    rfm_grade = serializers.CharField(source="segment.rfm_grade", read_only=True)
    churn_risk = serializers.BooleanField(source="segment.churn_risk", read_only=True)

    class Meta:
        model = Customer
        fields = ("id", "name", "email", "is_active", "joined_date", "rfm_grade", "churn_risk")


class CustomerSegmentSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)

    class Meta:
        model = CustomerSegment
        fields = "__all__"
