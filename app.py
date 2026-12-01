# app.py
from datetime import datetime
import os
from dotenv import load_dotenv
from flask import (
    Flask,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
import requests

load_dotenv()

app = Flask(__name__)

DISCORD_WEBHOOK_URL = os.environ.get('DISCORD_WEBHOOK_URL')
RECAPTCHA_SITE_KEY = os.environ.get('RECAPTCHA_SITE_KEY')
RECAPTCHA_SECRET_KEY = os.environ.get('RECAPTCHA_SECRET_KEY')


def verify_recaptcha(token, remote_ip):
    """Verifies the checkbox token with Google."""
    if not RECAPTCHA_SECRET_KEY:
        return True  # Fallback if testing locally without secret key

    verify_url = 'https://www.google.com/recaptcha/api/siteverify'
    data = {
        'secret': RECAPTCHA_SECRET_KEY,
        'response': token,
        'remoteip': remote_ip,
    }
    try:
        res = requests.post(verify_url, data=data, timeout=3)
        return res.json().get('success', False)
    except Exception as e:
        app.logger.error(f'reCAPTCHA check failed: {e}')
        return False


# Handle 404 errors by redirecting to the homepage
@app.errorhandler(404)
def page_not_found(e):
    return redirect(url_for('resume'))

@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(app.root_path, 'static'),
                               'src/favicon.ico', mimetype='image/vnd.microsoft.icon')

@app.route('/robots.txt')
def robots_txt():
    return send_from_directory(os.path.join(app.root_path, 'static'),
                               'robots.txt', mimetype='text/plain')

@app.route('/llms.txt')
def llms_txt():
    """Serves the llms.txt Markdown CV to AI agents."""
    return send_from_directory(
        os.path.join(app.root_path, 'static'),
        'llms.txt', 
        mimetype='text/markdown'
    )

@app.route('/')
def resume():
    """Renders the HTML resume page with the public site key."""
    return render_template('index.html', recaptcha_site_key=RECAPTCHA_SITE_KEY)

@app.route('/download-pdf', methods=['POST'])
def download_pdf():
    """Validates the CAPTCHA before serving the PDF file."""
    client_ip = request.headers.get('X-Forwarded-For', request.remote_addr).split(',')[0].strip()
    captcha_token = request.form.get('g-recaptcha-response')

    # 1. Reject if CAPTCHA was not checked or failed verification
    if not captcha_token or not verify_recaptcha(captcha_token, client_ip):
        return "reCAPTCHA verification failed. Please go back and try again.", 400

    # 2. Discord notification
    if DISCORD_WEBHOOK_URL:
        try:
            user_agent = request.headers.get('User-Agent', 'Unknown Device')
            referrer = request.referrer or 'Direct / None'

            location = 'Local / Private Network'
            if not client_ip.startswith(('127.', '192.168.', '10.', '::1')):
                try:
                    geo = requests.get(f'http://ip-api.com/json/{client_ip}', timeout=1.5).json()
                    if geo.get('status') == 'success':
                        location = f"{geo.get('city')}, {geo.get('region')}, {geo.get('country')}"
                except Exception:
                    location = 'Lookup Failed'

            payload = {
                'embeds': [{
                    'title': 'CV Downloaded!',
                    'color': 16766720,
                    'fields': [
                        {'name': 'Site', 'value': 'cv.blakerayvid.com', 'inline': True},
                        {'name': 'IP Address', 'value': client_ip, 'inline': True},
                        {'name': 'Location', 'value': location, 'inline': True},
                        {'name': 'Referrer', 'value': referrer, 'inline': True},
                        {'name': 'Device / Browser', 'value': user_agent[:100] + '...' if len(user_agent) > 100 else user_agent, 'inline': False}
                    ],
                    'footer': {'text': datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC') + ' | Railway'}
                }]
            }
            requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=2)
        except Exception as e:
            app.logger.error(f'Discord notification failed: {e}')

    # 3. Serve the PDF
    try:
        return send_from_directory(
            directory=app.root_path,
            path='blake-rayvid-cv.pdf',
            mimetype='application/pdf',
            as_attachment=True,
            download_name='blake-rayvid-cv.pdf'
        )
    except FileNotFoundError:
        return "Error: The PDF file was not found. The build process may have failed.", 500

@app.route('/log-print', methods=['POST'])
def log_print():
    """Logs browser print events (Ctrl+P / Cmd+P) to Discord."""
    if DISCORD_WEBHOOK_URL:
        try:
            client_ip = request.headers.get('X-Forwarded-For', request.remote_addr).split(',')[0].strip()
            user_agent = request.headers.get('User-Agent', 'Unknown Device')
            referrer = request.referrer or 'Direct / None'

            location = 'Local / Private Network'
            if not client_ip.startswith(('127.', '192.168.', '10.', '::1')):
                try:
                    geo = requests.get(f'http://ip-api.com/json/{client_ip}', timeout=1.5).json()
                    if geo.get('status') == 'success':
                        location = f"{geo.get('city')}, {geo.get('region')}, {geo.get('country')}"
                except Exception:
                    location = 'Lookup Failed'

            payload = {
                'embeds': [{
                    'title': 'CV Printed via Browser!',
                    'color': 3447003,  # Blue color
                    'fields': [
                        {'name': 'Action', 'value': 'Browser Print Dialog Opened', 'inline': True},
                        {'name': 'IP Address', 'value': client_ip, 'inline': True},
                        {'name': 'Location', 'value': location, 'inline': True},
                        {'name': 'Referrer', 'value': referrer, 'inline': True},
                        {'name': 'Device / Browser', 'value': user_agent[:100] + '...' if len(user_agent) > 100 else user_agent, 'inline': False}
                    ],
                    'footer': {'text': datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC') + ' | Railway'}
                }]
            }
            requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=2)
        except Exception as e:
            app.logger.error(f'Discord print notification failed: {e}')

    return {"status": "ok"}, 200

@app.route('/health')
def health_check():
    return {"status": "ok"}, 200

if __name__ == '__main__':
    app.run(debug=True)