from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_mail import Mail, Message  # Ensure 'flask-mail' is installed: pip install flask-mail
import requests
import json
import os
from datetime import datetime  # For logout timestamps

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Change to a secure random string

# Flask-Login setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Flask-Mail setup (configure with your email)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'rakshaksurya00@gmail.com'  # Replace with your email
app.config['MAIL_PASSWORD'] = 'lezj narr islh nkwx'
mail = Mail(app)

# User storage (JSON file for simplicity)
USERS_FILE = 'users.json'

# Global tracking for admin (in-memory; resets on restart)
active_users = set()  # Set of currently logged-in usernames
logout_history = []   # List of dicts: {'username': str, 'timestamp': str}

def load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_users(users):
    with open(USERS_FILE, 'w') as f:
        json.dump(users, f)

class User(UserMixin):
    def __init__(self, id, email):
        self.id = id
        self.email = email

@login_manager.user_loader
def load_user(user_id):
    users = load_users()
    if user_id in users:
        return User(user_id, users[user_id]['email'])
    return None

# OpenWeatherMap API key (replace with your own)
API_KEY = '556f3a9e0c87f2f88ce68c2d00d02f00'  # From openweathermap.org
BASE_URL = 'http://api.openweathermap.org/data/2.5/weather'
FORECAST_URL = 'http://api.openweathermap.org/data/2.5/forecast'

@app.route('/')
@login_required
def home():
    default_city = session.get('default_city', 'Delhi')
    weather_data = None
    if default_city:
        weather_data = get_weather(default_city)
    return render_template('home.html', weather=weather_data, default_city=default_city)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        users = load_users()
        if username in users:
            flash('Username already exists. Please choose another.')
            return redirect(url_for('register'))
        users[username] = {'email': email, 'password': password}
        save_users(users)
        flash('Registration successful! Please log in.')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        users = load_users()
        if username in users and users[username]['password'] == password:
            user = User(username, users[username]['email'])
            login_user(user)
            active_users.add(username)  # Track active user
            return redirect(url_for('home'))
        flash('Invalid username or password.')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    username = current_user.id
    active_users.discard(username)  # Remove from active users
    logout_history.append({'username': username, 'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')})
    if len(logout_history) > 10:  # Keep only last 10
        logout_history.pop(0)
    logout_user()
    return render_template('logout.html')

@app.route('/search', methods=['POST'])
@login_required
def search():
    city = request.form.get('city')
    if city:
        weather_data = get_weather(city)
        if weather_data:
            return render_template('home.html', weather=weather_data, default_city=session.get('default_city', 'Delhi'))
        else:
            flash('City not found or invalid. Please enter a valid Indian city.')
    return redirect(url_for('home'))

@app.route('/set_default', methods=['POST'])
@login_required
def set_default():
    city = request.form.get('default_city')
    if city:
        session['default_city'] = city
        flash(f'Default city set to {city}.')
    return redirect(url_for('home'))

@app.route('/forecast')
@login_required
def forecast():
    city = request.args.get('city', session.get('default_city', 'Delhi'))
    forecast_data = get_forecast(city)
    return render_template('forecast.html', forecast=forecast_data, city=city)

@app.route('/about_us', methods=['GET', 'POST'])
def about_us():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        message = request.form.get('message')
        
        # Send email to user (with sender specified)
        msg_user = Message(
            'Feedback Confirmation', 
            sender='noreply@yourweatherapp.com',  # <-- Add this
            recipients=[email]
        )
        msg_user.body = f'Hi {name},\n\nThank you for your feedback: {message}\n\nWe appreciate your input!\n\nBest,\nIndian Weather Team'
        mail.send(msg_user)
        
        # Send email to admin (with sender specified)
        msg_admin = Message(
            'New Feedback Received', 
            sender='noreply@yourweatherapp.com',  # <-- Add this (or use a different one if needed)
            recipients=['rakshaksurya00@gmail.com']  # <-- Replace with real admin email
        )
        msg_admin.body = f'Feedback from {name} ({email}):\n\n{message}'
        mail.send(msg_admin)
        
        flash('Feedback sent successfully! Check your email for confirmation.')
        return redirect(url_for('about_us'))
    return render_template('about_us.html')
@app.route('/admin')
@login_required
def admin():
    if current_user.id != 'admin':  # Only admin can access
        flash('Access denied.')
        return redirect(url_for('home'))
    users = load_users()
    stats = {
        'total_users': len(users),
        'active_users_count': len(active_users),
        'active_users': list(active_users),
        'logout_history': logout_history,
        'all_users': users
    }
    return render_template('admin.html', stats=stats)

@app.route('/remove_user/<username>', methods=['POST'])
@login_required
def remove_user(username):
    if current_user.id != 'admin':
        flash('Access denied.')
        return redirect(url_for('home'))
    users = load_users()
    if username in users:
        if username == 'admin':
            flash('Cannot remove the admin user.')
            return redirect(url_for('admin'))
        del users[username]
        save_users(users)
        active_users.discard(username)  # Log out if active
        flash(f'User {username} has been removed.')
    else:
        flash('User not found.')
    return redirect(url_for('admin'))

def get_weather(city):
    params = {'q': f'{city},IN', 'appid': API_KEY, 'units': 'metric'}
    response = requests.get(BASE_URL, params=params)
    if response.status_code == 200:
        data = response.json()
        return {
            'city': data['name'],
            'temp': data['main']['temp'],
            'humidity': data['main']['humidity'],
            'wind_speed': data['wind']['speed'],
            'description': data['weather'][0]['description'].capitalize(),
            'icon': data['weather'][0]['icon']
        }
    return None

def get_forecast(city):
    params = {'q': f'{city},IN', 'appid': API_KEY, 'units': 'metric'}
    response = requests.get(FORECAST_URL, params=params)
    if response.status_code == 200:
        data = response.json()
        forecast = []
        for item in data['list'][:5]:
            forecast.append({
                'date': item['dt_txt'],
                'temp': item['main']['temp'],
                'description': item['weather'][0]['description'].capitalize(),
                'icon': item['weather'][0]['icon']
            })
        return forecast
    return None


if __name__ == '__main__':
    app.run(debug=True)