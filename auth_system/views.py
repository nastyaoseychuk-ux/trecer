
from django.shortcuts import redirect, render
from django.contrib.auth import login, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.db import IntegrityError, transaction


def register_page(request):
    if request.method == "POST":
        form = UserCreationForm(request.POST)

        if form.is_valid():
            try:
                with transaction.atomic():
                    user = form.save()

                login(request, user)
                return redirect("plans:task_list")

            except IntegrityError:
                form.add_error(
                    "username",
                    "Це ім'я користувача вже зайняте. Обери інше."
                )
    else:
        form = UserCreationForm()

    context = {"form": form}
    return render(request, "register.html", context)


def login_page(request):
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect("plans:task_list")
    else:
        form = AuthenticationForm()

    context = {"form": form}
    return render(request, "login.html", context)


def logout_page(request):
    if request.user.is_authenticated:
        logout(request)

    return redirect("plans:task_list")
