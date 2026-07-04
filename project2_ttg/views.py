from django.shortcuts import render,redirect
from django.contrib import messages
from core.models import Contact

def home(request):
    return render(request, 'home.html')

def about(request):
    return render(request, 'about.html')

def account(request):
    return render(request, 'account.html')

def contact(request):

    if request.method == "POST":

        full_name = request.POST.get("full_name")
        email = request.POST.get("email")
        subject = request.POST.get("subject")
        message = request.POST.get("message")

        # Validation
        if not full_name or not email or not subject or not message:
            messages.error(
                request,
                "Please fill in all fields."
            )
            return redirect("contact")

        # Save message
        Contact.objects.create(
            full_name=full_name,
            email=email,
            subject=subject,
            message=message
        )

        messages.success(
            request,
            "Your message has been sent successfully."
        )

        return redirect("contact")

    return render(request,"contact.html")