from rest_framework import serializers


class MessageRequestSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=2000, trim_whitespace=True)
    session_key = serializers.UUIDField()
