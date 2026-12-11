from datetime import date
from decimal import Decimal, InvalidOperation
from django.db import connection, transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status


class OrderListCreateAPIView(APIView):

    # CREATE ORDER
    def post(self, request):

        customer_id = request.data.get("customer_id")
        amount = request.data.get("amount")
        order_status = request.data.get("status", "pending")
        order_date = request.data.get("order_date")

        # Validation
        try:
            customer_id = int(customer_id)
            amount = Decimal(str(amount))
            order_date = date.fromisoformat(order_date)

        except (TypeError, ValueError, InvalidOperation):
            return Response(
                {"error": "Invalid customer_id, amount or order_date"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if customer_id <= 0 or amount <= 0:
            return Response(
                {"error": "Customer ID and amount must be positive"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if order_status not in ["pending", "completed", "cancelled"]:
            return Response(
                {"error": "Invalid order status"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Insert into parent table
        with transaction.atomic():

            with connection.cursor() as cursor:

                cursor.execute(
                    """
                    INSERT INTO orders
                    (customer_id, amount, status, order_date)

                    VALUES (%s, %s, %s, %s)

                    RETURNING
                    id,
                    customer_id,
                    amount,
                    status,
                    order_date
                    """,
                    [
                        customer_id,
                        amount,
                        order_status,
                        order_date
                    ]
                )

                row = cursor.fetchone()

        return Response(
            {
                "message": "Order created successfully",
                "order": {
                    "id": row[0],
                    "customer_id": row[1],
                    "amount": str(row[2]),
                    "status": row[3],
                    "order_date": row[4].isoformat()
                }
            },
            status=status.HTTP_201_CREATED
        )

    # GET ORDERS BY DATE RANGE
    def get(self, request):

        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")

        try:
            start_date = date.fromisoformat(start_date)
            end_date = date.fromisoformat(end_date)

        except (TypeError, ValueError):
            return Response(
                {
                    "error": "Provide valid start_date and end_date"
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        if start_date >= end_date:
            return Response(
                {"error": "start_date must be before end_date"},
                status=status.HTTP_400_BAD_REQUEST
            )

        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT
                    id,
                    customer_id,
                    amount,
                    status,
                    order_date

                FROM orders

                WHERE order_date >= %s
                AND order_date < %s

                ORDER BY order_date DESC

                LIMIT 100
                """,
                [start_date, end_date]
            )

            rows = cursor.fetchall()

        orders = [
            {
                "id": row[0],
                "customer_id": row[1],
                "amount": str(row[2]),
                "status": row[3],
                "order_date": row[4].isoformat()
            }
            for row in rows
        ]

        return Response({
            "total_returned": len(orders),
            "orders": orders
        })


class OrderExplainAPIView(APIView):

    def get(self, request):

        try:
            start_date = date.fromisoformat(
                request.query_params.get("start_date")
            )

            end_date = date.fromisoformat(
                request.query_params.get("end_date")
            )

        except (TypeError, ValueError):
            return Response(
                {"error": "Valid start_date and end_date required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if start_date >= end_date:
            return Response(
                {"error": "Invalid date range"},
                status=status.HTTP_400_BAD_REQUEST
            )

        with connection.cursor() as cursor:

            cursor.execute(
                """
                EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)

                SELECT *
                FROM orders

                WHERE order_date >= %s
                AND order_date < %s
                """,
                [start_date, end_date]
            )

            plan = [row[0] for row in cursor.fetchall()]

        return Response({
            "query_plan": plan
        })