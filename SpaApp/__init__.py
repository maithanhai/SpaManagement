import cloudinary
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

app = Flask(__name__)
app.secret_key = "ashdbajshdbaskdbajskdbahj34234sdb"
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://43qnLeNrecqvtxN.root:a0IahAqfITS2kRaj@gateway01.ap-northeast-1.prod.aws.tidbcloud.com:4000/spadb?charset=utf8mb4"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = True

cloudinary.config(
    cloud_name = "ducouuixg",
    api_key = "222724154773865",
    api_secret = "im6x_Bg68qbbPgx9RYalYAm5iwY"
)

db = SQLAlchemy(app)
login =LoginManager(app)