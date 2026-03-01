import requests
import random
import string
import time
import re  # <-- This is already imported at the top

BASE_URL = "https://api.mail.tm"

def random_name(length=10):
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))

def get_domains():
    r = requests.get(f"{BASE_URL}/domains")
    return r.json()['hydra:member'][0]['domain']

def register_account(email, password):
    payload = {"address": email, "password": password}
    r = requests.post(f"{BASE_URL}/accounts", json=payload)
    return r.status_code in [201, 422]

def get_token(email, password):
    payload = {"address": email, "password": password}
    r = requests.post(f"{BASE_URL}/token", json=payload)
    return r.json()['token']

def get_messages(token):
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.get(f"{BASE_URL}/messages", headers=headers)
    return r.json().get('hydra:member', [])

def read_message(token, message_id):
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.get(f"{BASE_URL}/messages/{message_id}", headers=headers)
    return r.json()

def generate_temp_mail_account():
    username = random_name()
    password = random_name(12)
    domain = get_domains()
    email = f"{username}@{domain}"
    register_account(email, password)
    token = get_token(email, password)
    return email, password, token

def wait_for_emails(token, expected_count=2, timeout=90, interval=5):
    attempts = timeout // interval
    for _ in range(attempts):
        inbox = get_messages(token)
        if len(inbox) >= expected_count:
            return inbox[:expected_count]
        time.sleep(interval)
    return get_messages(token)

def extract_otp(text):
    match = re.search(r'\b\d{6}\b', text)
    return match.group(0) if match else None

def get_otp_from_first_email(token):
    emails = wait_for_emails(token, expected_count=1)

    if not emails:
        print("❌ No email received.")
        return None

    msg = read_message(token, emails[0]['id'])
    otp = extract_otp(msg['text'])

    if otp:
        print("🔐 Extracted OTP:", otp)
    else:
        print("❌ OTP not found in email.")

    return otp

def print_second_email(token, emails):
    if len(emails) < 2:
        print("❌ Less than 2 emails available.")
        return

    msg = read_message(token, emails[1]['id'])
    print("\n📧 Full Email Content (2nd Email):\n")
    print(msg['text'])

def extract_specific_link(text):
    """Extract password reset link from email text"""
    print("\n🔍 Searching for reset link in email content...")
    
    # re is already imported at the top, so we can use it directly
    
    # Clean the text - sometimes it has HTML tags
    if "<html>" in text.lower():
        # Extract plain text from HTML
        text = re.sub(r'<[^>]+>', ' ', text)
    
    # Split into lines for better searching
    lines = text.split('\n')
    
    # Look for lines containing reset/password keywords
    for i, line in enumerate(lines):
        line_lower = line.lower()
        if any(keyword in line_lower for keyword in ['reset', 'password', 'recover', 'change']):
            print(f"📝 Found keyword line: {line[:100]}...")
            
            # Check this line for URL
            url_pattern = r'https?://[^\s<>"\']+'
            matches = re.findall(url_pattern, line)
            if matches:
                url = matches[0].strip()
                # Clean URL
                url = re.sub(r'[.,;<>"\']+$', '', url)
                if 'microsoft' in url.lower() or 'live.com' in url.lower():
                    print(f"✅ Found Microsoft reset link: {url}")
                    return url
            
            # Check next few lines for URL
            for j in range(i+1, min(i+5, len(lines))):
                next_line = lines[j]
                matches = re.findall(url_pattern, next_line)
                if matches:
                    url = matches[0].strip()
                    url = re.sub(r'[.,;<>"\']+$', '', url)
                    if 'microsoft' in url.lower() or 'live.com' in url.lower():
                        print(f"✅ Found Microsoft reset link (next line): {url}")
                        return url
    
    # If above didn't work, search entire text for Microsoft URLs
    print("🔍 Searching entire email for Microsoft URLs...")
    
    # Specific Microsoft patterns
    patterns = [
        r'https://account\.live\.com/resetpassword\.aspx\?[^\s<>"\']+',
        r'https://login\.live\.com/.*resetpassword[^\s<>"\']*',
        r'https://account\.live\.com/password/reset\?[^\s<>"\']+',
        r'https://.*microsoft\.com.*reset[^\s<>"\']*',
        r'https://.*\.live\.com/[^\s<>"\']*'
    ]
    
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            url = matches[0].strip()
            url = re.sub(r'[.,;<>"\']+$', '', url)
            print(f"✅ Found link with pattern: {url}")
            return url
    
    # Last resort: find any URL
    print("🔍 Looking for any URL...")
    all_urls = re.findall(r'https?://[^\s<>"\']+', text)
    for url in all_urls:
        url = url.strip()
        url = re.sub(r'[.,;<>"\']+$', '', url)
        if 'http' in url.lower():
            print(f"⚠️ Found generic URL (not Microsoft): {url[:100]}")
            # Return it anyway - might work
            return url
    
    print("❌ No reset link found in email")
    print("📧 First 500 chars of email:")
    print(text[:500])
    return None

def get_reset_link_from_email(token):
    """Get the password reset link from email"""
    print("📬 Checking emails for reset link...")
    
    emails = get_messages(token)
    print(f"📧 Found {len(emails)} emails in inbox")
    
    for i, email in enumerate(emails):
        print(f"\n📨 Checking email {i+1}:")
        print(f"   Subject: {email.get('subject', 'No Subject')}")
        print(f"   From: {email.get('from', {}).get('address', 'Unknown')}")
        
        msg = read_message(token, email['id'])
        text = msg.get('text', '') or msg.get('html', '')
        
        # Check if it's a reset email
        subject = email.get('subject', '').lower()
        if any(keyword in subject for keyword in ['reset', 'password', 'recover']):
            print("   🔍 This looks like a reset email!")
            link = extract_specific_link(text)
            if link:
                print(f"   ✅ Found reset link!")
                return link
    
    # If no email matched by subject, check all emails
    print("\n🔍 No reset email found by subject, checking all emails...")
    for i, email in enumerate(emails):
        msg = read_message(token, email['id'])
        text = msg.get('text', '') or msg.get('html', '')
        
        link = extract_specific_link(text)
        if link:
            print(f"✅ Found reset link in email {i+1}")
            return link
    
    return None