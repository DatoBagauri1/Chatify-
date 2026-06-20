from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .models import Business


class BusinessListView(LoginRequiredMixin, ListView):
    model = Business
    template_name = "businesses/list.html"
    context_object_name = "businesses"

    def get_queryset(self):
        return Business.objects.filter(owner=self.request.user)


class BusinessCreateView(LoginRequiredMixin, CreateView):
    model = Business
    fields = ["name", "industry", "description"]
    template_name = "businesses/form.html"
    success_url = reverse_lazy("business-list")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = "Add Business"
        ctx["submit_label"] = "Create"
        return ctx


class BusinessUpdateView(LoginRequiredMixin, UpdateView):
    model = Business
    fields = ["name", "industry", "description"]
    template_name = "businesses/form.html"
    success_url = reverse_lazy("business-list")

    def get_queryset(self):
        return Business.objects.filter(owner=self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = "Edit Business"
        ctx["submit_label"] = "Save changes"
        return ctx


class BusinessDeleteView(LoginRequiredMixin, DeleteView):
    model = Business
    template_name = "businesses/confirm_delete.html"
    success_url = reverse_lazy("business-list")

    def get_queryset(self):
        return Business.objects.filter(owner=self.request.user)
