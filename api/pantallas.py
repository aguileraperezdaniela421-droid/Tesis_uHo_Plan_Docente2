"""Pantallas (con sesión) para crear y revocar los tokens propios."""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from .forms import TokenForm
from .models import TokenAPI


class TokensView(View):
    template_name = 'api/tokens.html'

    def mostrar(self, form, nuevo=None):
        return render(self.request, self.template_name, {
            'form': form,
            'tokens': self.request.user.tokens_api.all(),
            # El token en claro solo existe en esta respuesta: no se guarda ni se envía en mensajes.
            'nuevo': nuevo,
        })

    def get(self, request):
        return self.mostrar(TokenForm())

    def post(self, request):
        form = TokenForm(request.POST)
        if form.is_valid():
            try:
                _, secreto = TokenAPI.emitir(request.user, form.cleaned_data['nombre'])
            except ValidationError as error:
                form.add_error(None, error)
            else:
                return self.mostrar(TokenForm(), nuevo=secreto)
        return self.mostrar(form)


class RevocarView(View):
    def post(self, request, pk):
        token = get_object_or_404(TokenAPI, pk=pk, usuario=request.user)
        token.revocar()
        messages.success(request, f'Token «{token.nombre}» revocado.')
        return redirect('api:tokens')
