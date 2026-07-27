from decimal import Decimal

from django.db.models import Prefetch
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.parcels.models import Parcel, ParcelEvent
from apps.platform.serializers import QuoteSerializer
from apps.platform.services import quote_delivery


@extend_schema(tags=["Public"], summary="Public fare quote")
class PublicQuoteView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = QuoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = quote_delivery(**serializer.validated_data)
        data["currency"] = "BDT"
        return Response({"success": True, "data": data, "error": None})


@extend_schema(tags=["Public"], summary="Public parcel tracking")
class PublicTrackView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        tracking = (request.data.get("tracking_number") or "").strip()
        if not tracking:
            return Response(
                {"success": False, "data": None, "error": "tracking_number is required"},
                status=400,
            )
        parcel = (
            Parcel.objects.filter(tracking_number__iexact=tracking, is_deleted=False)
            .select_related("branch", "deliveryman")
            .prefetch_related(
                Prefetch("events", queryset=ParcelEvent.objects.order_by("created_at"))
            )
            .first()
        )
        if not parcel:
            return Response(
                {"success": False, "data": None, "error": "Parcel not found"},
                status=404,
            )

        payload = {
            "tracking_number": parcel.tracking_number,
            "status": parcel.status,
            "recipient_name": parcel.recipient_name,
            "recipient_area": parcel.recipient_area,
            "recipient_address": parcel.recipient_address,
            "branch_name": parcel.branch.name if parcel.branch_id else None,
            "cod_amount": str(parcel.cod_amount or Decimal("0")),
            "delivery_charge": str(parcel.delivery_charge or Decimal("0")),
            "created_at": parcel.created_at,
            "updated_at": parcel.updated_at,
            "events": [
                {
                    "status": e.status,
                    "note": e.note,
                    "created_at": e.created_at,
                }
                for e in parcel.events.all()
            ],
        }
        return Response({"success": True, "data": payload, "error": None})
