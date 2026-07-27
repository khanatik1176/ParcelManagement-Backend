from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is not None:
        error_payload = response.data
        if isinstance(error_payload, dict) and "detail" in error_payload:
            message = error_payload["detail"]
        else:
            message = error_payload

        response.data = {
            "success": False,
            "data": None,
            "error": message,
        }
        return response

    return Response(
        {
            "success": False,
            "data": None,
            "error": "An unexpected error occurred.",
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
