
from django.shortcuts import redirect, render
from django.contrib.auth import authenticate, login
from django.contrib import messages
from .forms import CustomUserLogin
from django.contrib.auth import logout

# Create your views here.
def login_user(request):
    if request.method == 'POST':
        username = request.POST.get('email')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        
        if user is not None and user.is_staff:
            login(request, user)
            return redirect('upload_file')  
        else:
            messages.error(request, 'Invalid credentials or not a staff account.')
            return redirect('login_user')  
    form_login = CustomUserLogin()
    return render(request, "login.html", {"form_login": form_login})


def logout_user(request):
    if(logout(request)):
        return redirect('login_user')
    return redirect('login_user')

