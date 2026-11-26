import datetime
import re

# Global data stores
wirechat_user = {}
message_log = []

def phone_number_verificaton(phone_num):
    """Validates that a phone number starts with '+' followed by 7 to 15 digits."""
    pattern = r"^\+[1-9]\d{6,14}$"
    return bool(re.match(pattern, phone_num))

def register_you_new_account():
    """Dynamically register new user to wirechat"""
    print("\n  Create a Wirechat Account")
    choose_name = input("Enter Your Full Name: ").strip()
    if not choose_name:
        print('\n❌ Your name cannot be empty.')
        return
        
    phone_num = input('Enter your phone num. e.g +2347061134514: ').strip()
    
    if not phone_number_verificaton(phone_num):
        print("❌ Your number is invalid. It must follow the '+countrycode' format.")
        return
        
    if phone_num in wirechat_user:
        print('❌ This number has already been registered on wirechat!')
        return
        
    wirechat_user[phone_num] = {"name": choose_name, "contacts": set()}
    print(f'🎉 Success! Welcome to Wirechat, {choose_name} ({phone_num})')

def add_friend(my_phone):
    """Adds a verified phone num to the current user's contact list."""
    print("\n == Add a new contact ==")
    phone_num_to_add = input("Enter the phone number to add: ").strip()
    
    if my_phone == phone_num_to_add:
        print('⚠️ You cannot add your own phone number.')
        return
    
    if phone_num_to_add not in wirechat_user:
        print('❌ Registration error: This number does not have a Wirechat account.')
        return
        
    if phone_num_to_add in wirechat_user[my_phone]['contacts']:
        print('💬 This number is already in your contact list.')
        return
        
    wirechat_user[my_phone]['contacts'].add(phone_num_to_add)
    wirechat_user[phone_num_to_add]['contacts'].add(my_phone)
    
    friends_name = wirechat_user[phone_num_to_add]['name']
    print(f'✅ Success! {friends_name} has been added to your contact list.')

def send_message(my_phone):
    """Allow the logged-in user to send a message to a contact."""
    print('\n💬 == Send a message ==')
    my_contacts = list(wirechat_user[my_phone]['contacts'])
    
    if not my_contacts:
        print('Your contact list is empty. Add a friend first!')
        return
    
    print('Your contacts:')
    for index, phone in enumerate(my_contacts, 1):
        # 🔴 FIXED ERROR: Changed inner single quotes 'name' to double quotes "name".
        # Previously, '{wirechat_user[phone]['name']}' broke Python syntax.
        print(f'  {index}. {wirechat_user[phone]["name"]} ({phone})')
        
    try:
        choice = int(input("Select contact number to message: ")) - 1
        if choice < 0 or choice >= len(my_contacts):
            print('❌ Invalid selection.')
            return
        recipient = my_contacts[choice]
    except ValueError:
        print("❌ Please enter a valid number selection.")
        return
        
    text = input('Type your message: ').strip()
    if not text:
        print("❌ Cannot send an empty message.")
        return
    
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    message_log.append({
        "sender": my_phone,
        "receiver": recipient,
        "message": text,
        "time": timestamp
    })
    print("✅ Message sent successfully!")
    
def view_messages(my_phone):
    """Displays the chat history with a selected contact."""
    print("\n == VIEW CHAT HISTORY ==")
    my_contacts = list(wirechat_user[my_phone]['contacts'])
    
    if not my_contacts:
        print("You don't have any contacts yet.")
        return
    
    print('Select a contact to view chat history:')
    for index, phone in enumerate(my_contacts, 1):
        # 🔴 FIXED ERROR: Changed inner single quotes 'name' to double quotes "name" here as well.
        print(f' {index}. {wirechat_user[phone]["name"]} ({phone})')
    
    try:
        choice = int(input("Select choice: ")) - 1
        if choice < 0 or choice >= len(my_contacts):
            print("❌ Invalid selection.")
            return
        recipient = my_contacts[choice]   
    except (ValueError, IndexError):
        print("❌ Invalid selection.")
        return
    
    print(f'\n💬 Chat History with {wirechat_user[recipient]["name"]}:')
    has_history = False
    
    for msg in message_log:
        # 🔴 FIXED ERROR: Changed msg['reciever'] to msg["receiver"] (swapped 'ei' typo).
        # Previously, this line would throw a KeyError and crash the program because the key didn't match.
        if (msg["sender"] == my_phone and msg["receiver"] == recipient) or \
           (msg["sender"] == recipient and msg["receiver"] == my_phone):
                sender_name = "You" if msg["sender"] == my_phone else wirechat_user[recipient]['name']
                print(f'[{msg["time"]}] {sender_name}: {msg["message"]}')
                has_history = True
                
    if not has_history:
        print('No messages exchanged with this user yet.')

def main_wirechat_app():
    """Main terminal menu manager."""
    logged_in_user = None
    
    while True:
        if not logged_in_user:
            print("\n  =========================")
            print("     WELCOME TO WIRECHAT")
            print(' ============================')
            print("1. Register New Account")
            print('2. Login to Account')
            print("3. Exit program")
            
            option = input("Choose option (1-3): ").strip()
            if option == "1":
                register_you_new_account()
            elif option == "2":
                print("\n Login to wirechat")
                phone = input("Enter your registered phone number: ").strip()
                if phone in wirechat_user:
                    logged_in_user = phone
                    print(f"👋 Welcome back, {wirechat_user[phone]['name']}!")
                else:
                    print("❌ Account number not found. Please register first.")
            elif option == "3":
                print("👋 Goodbye! ")
                break
            else:
                print("❌ Invalid Option.")
        else:
            print(f'\n      =======================================')
            print(f"         WIRECHAT MENU ({wirechat_user[logged_in_user]['name']})")
            print("    ============================================")
            print('1. Add a Friend')  
            print('2. Send a Message')    
            print('3. View Chat History')   
            print("4. Log Out")
            
            option = input("Choose option (1-4): ").strip() 
            if option == "1":
                add_friend(logged_in_user)
            elif option == "2":
                send_message(logged_in_user)
            elif option == "3":
                view_messages(logged_in_user)
            elif option == "4":
                print("Logged out successfully.")
                logged_in_user = None
            else:
                print("❌ Invalid Option.")

if __name__ == "__main__":
    main_wirechat_app()
