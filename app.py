"""Vercel Flask entry point wrapping the shared Capsule WSGI gateway."""
from flask import Flask
from gateway import application
app=Flask(__name__,static_folder=None)
app.wsgi_app=application
