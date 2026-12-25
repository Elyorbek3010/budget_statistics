"""REST API views for system and custom categories."""

from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Category
from .permissions import IsCustomCategoryOwner
from .serializers import (
    CategoryCreateSerializer,
    CategorySerializer,
    CategoryUpdateSerializer,
)


def _visible_categories_for_user(user: object) -> QuerySet[Category]:
    """Return shared system categories and custom categories owned by user."""
    return Category.objects.filter(Q(user__isnull=True) | Q(user=user))


class CategoryListCreateView(APIView):
    """List visible categories or create a custom category for the current user."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Categories"],
        summary="List system and custom categories",
        parameters=[
            OpenApiParameter(
                name="category_type",
                type=OpenApiTypes.STR,
                enum=[Category.CategoryType.INCOME, Category.CategoryType.EXPENSE],
                required=False,
                description="Filter by INCOME or EXPENSE.",
            ),
            OpenApiParameter(
                name="is_active",
                type=OpenApiTypes.BOOL,
                required=False,
                description="Filter by active status (true/false).",
            ),
        ],
        responses={
            200: CategorySerializer(many=True),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request: Request) -> Response:
        queryset = _visible_categories_for_user(request.user)

        category_type = request.query_params.get("category_type")
        if category_type:
            normalized_type = category_type.strip().upper()
            if normalized_type not in Category.CategoryType.values:
                return Response(
                    {"category_type": "Invalid category_type. Use INCOME or EXPENSE."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(category_type=normalized_type)

        is_active_param = request.query_params.get("is_active")
        if is_active_param is not None:
            lowered = is_active_param.strip().lower()
            if lowered in {"true", "1"}:
                queryset = queryset.filter(is_active=True)
            elif lowered in {"false", "0"}:
                queryset = queryset.filter(is_active=False)
            else:
                return Response(
                    {"is_active": "Invalid boolean value. Use true or false."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        return Response(
            CategorySerializer(queryset, many=True).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Categories"],
        summary="Create a custom category",
        request=CategoryCreateSerializer,
        responses={
            201: CategorySerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = CategoryCreateSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        category = serializer.save()
        return Response(
            CategorySerializer(category).data,
            status=status.HTTP_201_CREATED,
        )


class CategoryDetailView(APIView):
    """Retrieve, update, or soft-delete a category."""

    permission_classes = [IsAuthenticated]

    def get_permissions(self) -> list[object]:
        if self.request.method in {"PATCH", "DELETE"}:
            return [IsAuthenticated(), IsCustomCategoryOwner()]
        return [IsAuthenticated()]

    def _get_category(self, request: Request, category_id: str) -> Category:
        category = get_object_or_404(
            _visible_categories_for_user(request.user),
            id=category_id,
        )
        self.check_object_permissions(request, category)
        return category

    @extend_schema(
        tags=["Categories"],
        summary="Retrieve a category",
        responses={
            200: CategorySerializer,
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Category not found"),
        },
    )
    def get(self, request: Request, category_id: str) -> Response:
        category = self._get_category(request, category_id)
        return Response(CategorySerializer(category).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Categories"],
        summary="Update a custom category",
        request=CategoryUpdateSerializer,
        responses={
            200: CategorySerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Authentication required"),
            403: OpenApiResponse(description="System categories cannot be modified"),
            404: OpenApiResponse(description="Category not found"),
        },
    )
    def patch(self, request: Request, category_id: str) -> Response:
        category = self._get_category(request, category_id)
        serializer = CategoryUpdateSerializer(
            instance=category,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return Response(CategorySerializer(updated).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Categories"],
        summary="Deactivate (soft-delete) a custom category",
        responses={
            200: CategorySerializer,
            401: OpenApiResponse(description="Authentication required"),
            403: OpenApiResponse(description="System categories cannot be deleted"),
            404: OpenApiResponse(description="Category not found"),
        },
    )
    def delete(self, request: Request, category_id: str) -> Response:
        category = self._get_category(request, category_id)
        if category.is_active:
            category.is_active = False
            category.save(update_fields=["is_active", "updated_at"])
        return Response(CategorySerializer(category).data, status=status.HTTP_200_OK)
