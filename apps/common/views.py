from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@extend_schema(
    tags=["Health"],
    summary="Health check",
    description="Lightweight liveness probe for the API process.",
)
@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(_request):
    return Response({"success": True, "data": {"status": "ok"}, "error": None})
