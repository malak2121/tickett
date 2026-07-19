import os

class Config:
    SQLALCHEMY_DATABASE_URI = 'mysql+pymysql://root:root1234@localhost/gestion_produits'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = 'change-cette-cle-plus-tard'

    ADMIN_USERNAME = 'admin'
    ADMIN_PASSWORD = 'admin123'