from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.utils import timezone
def admin_login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)

        if user is not None:

            if user.role == 'superadmin':
                login(request, user)
                return render(request, 'admin/')
            else:
                messages.error(request, 'Invalid creditionals')
        else:
            messages.error(request, 'Invalid username or password')
        
def teacher_login_view(request):

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(request, username=username, password=password)

        if user is not None:
            print("Username:", user.username)
            print("Role:", repr(user.role))

            if user.role.strip().lower() == 'teacher':
                login(request, user)
                messages.success(request, 'Login successful as Teacher')
                return redirect('teacher_dashboard')
            else:
                messages.error(request, f'Role is "{user.role}"')

        else:
            messages.error(request, 'Invalid username or password')

    return render(request, 'teacher_login.html')











def hod_login_view(request):

    if request.method == 'POST':

        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:

            if user.role == 'hod':

                login(request, user)

                # Save login time
                request.session['login_time'] = timezone.now().isoformat()

                messages.success(
                    request,
                    'Login successful as HOD'
                )

                return redirect('hod_dashboard')

            else:

                messages.error(
                    request,
                    'Invalid Login'
                )

        else:

            messages.error(
                request,
                'Invalid username or password'
            )

    return render(
        request,
        'hod_login.html'
    )

def student_login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)

        if user is not None:

            if user.role == 'student':
                login(request, user)
                messages.success(request, 'Login successful as Student')
                return redirect('student_dashboard')
            
            else:
                messages.error(request, 'Invalid Login')
        else:
            messages.error(request, 'Invalid username or password')

    return render(request, 'student_login.html')








def logout_view(request):
    logout(request)
    messages.success(request, 'Logged out successfully.')
    return redirect('account')