# core/views.py
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from rest_framework.permissions import AllowAny

@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    email = request.data.get('email')
    password = request.data.get('password')
    
    # Specific error messages
    if not email and not password:
        return Response({"error": "Email and password are required"}, status=400)
    if not email:
        return Response({"error": "Email is required"}, status=400)
    if not password:
        return Response({"error": "Password is required"}, status=400)
    
    if User.objects.filter(username=email).exists():
        return Response({"error": "An account with this email already exists"}, status=400)
    
    user = User.objects.create_user(username=email, email=email, password=password)
    token = RefreshToken.for_user(user).access_token
    return Response({
        "message": "User registered successfully",
        "jwt": str(token),
        "email": user.email
    })


@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    email = request.data.get('email')
    password = request.data.get('password')
    
    # Specific error messages
    if not email and not password:
        return Response({"error": "Email and password are required"}, status=400)
    if not email:
        return Response({"error": "Email is required"}, status=400)
    if not password:
        return Response({"error": "Password is required"}, status=400)
    
    user = authenticate(username=email, password=password)
    if not user:
        return Response({"error": "Invalid email or password"}, status=401)
    
    token = RefreshToken.for_user(user).access_token
    return Response({
        "message": "Login successful",
        "jwt": str(token),
        "email": user.email
    })

