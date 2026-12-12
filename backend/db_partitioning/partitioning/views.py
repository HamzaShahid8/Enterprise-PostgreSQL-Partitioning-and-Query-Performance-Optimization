
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import connection, transaction

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status


class OrderListCreateAPIView(APIView):

    # ==========================================
    # CREATE ORDER
    # ==========================================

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

        if not amount.is_finite():
            return Response(
                {"error": "Amount must be a finite number"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if order_status not in ["pending", "completed", "cancelled"]:
            return Response(
                {"error": "Invalid order status"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Insert into partitioned parent table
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

    # ==========================================
    # GET ORDERS WITH PAGINATION
    # ==========================================

    def get(self, request):

        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")

        page = request.query_params.get("page", "1")
        page_size = request.query_params.get("page_size", "1000")

        # Pagination validation
        try:
            page = int(page)
            page_size = int(page_size)

            if page < 1 or page_size < 1 or page_size > 5000:
                raise ValueError

        except (ValueError, TypeError):
            return Response(
                {
                    "error": "Invalid pagination parameters",
                    "message": "Page must be positive and page_size must be between 1 and 5000"
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Optional date validation
        conditions = []
        params = []

        if start_date or end_date:

            if not start_date or not end_date:
                return Response(
                    {"error": "Provide both start_date and end_date"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            try:
                start_date = date.fromisoformat(start_date)
                end_date = date.fromisoformat(end_date)

            except (TypeError, ValueError):
                return Response(
                    {"error": "Invalid date format. Use YYYY-MM-DD"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if start_date >= end_date:
                return Response(
                    {"error": "start_date must be before end_date"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            conditions.append("order_date >= %s")
            params.append(start_date)

            conditions.append("order_date < %s")
            params.append(end_date)

        # Build WHERE clause
        where_clause = ""

        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)

        # Calculate pagination offset
        offset = (page - 1) * page_size

        with connection.cursor() as cursor:

            # Total matching records
            cursor.execute(
                f"""
                SELECT COUNT(*)
                FROM orders
                {where_clause}
                """,
                params
            )

            total_records = cursor.fetchone()[0]

            # Fetch paginated records
            cursor.execute(
                f"""
                SELECT
                    id,
                    customer_id,
                    amount,
                    status,
                    order_date

                FROM orders

                {where_clause}

                ORDER BY order_date DESC, id DESC

                LIMIT %s OFFSET %s
                """,
                params + [page_size, offset]
            )

            rows = cursor.fetchall()

        # Convert database records into JSON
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

        total_pages = (
            (total_records + page_size - 1) // page_size
        )

        return Response(
            {
                "total_records": total_records,
                "total_returned": len(orders),
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages,

                "next_page": (
                    page + 1
                    if page < total_pages
                    else None
                ),

                "previous_page": (
                    page - 1
                    if page > 1 and total_pages > 0
                    else None
                ),

                "orders": orders
            },
            status=status.HTTP_200_OK
        )


# ==========================================
# QUERY EXECUTION PLAN
# ==========================================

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

            plan = [
                row[0]
                for row in cursor.fetchall()
            ]

        return Response(
            {
                "query_plan": plan
            },
            status=status.HTTP_200_OK
        )