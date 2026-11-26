import datetime
import re


wirechat_user = {}
message_log = []

def phone_number_verificaton(phone_num):
     """
    Validates that a phone number starts with '+' followed by 7 to 15 digits.
    Example of valid formats: +2348012345678, +14155552671
    """
    # patterns for intanational numbbers
     pattern = r"^\+[1-9]\d{6,14}$"
     if re.match(pattern, phone_num):
         return True
     return False
def register_you_new_account():
    """ Dynamically register new user to wirechat """
    print("\n  Create a Wirechat Account")
    choose_name = input("Enter Your Full Name:").strip()
    if not choose_name:
        print('\n your name can not be empty')
        return
    phone_num  = input('Enter your  phone num. e.g +234 7061134514 and +1 2454535424:')
    #step 1 validate num format
    if not phone_number_verificaton(phone_num):
        print('Your number is invalid❌ and do not follow the '+' country format and code')
        return
    #step 2 check if number is already in use
    if phone_num in wirechat_user:
        print('This number has already been registered on an account here on wirechat! ')
    
        return
    #step 3 register user with an empty set for contacts
    wirechat_user[phone_num] = {"name": choose_name, "contacts": set()}
    print(f'🎉 success! welcome to wirechat, {choose_name} ({phone_num})')
def add_friend(my_phone):
    """Adds a verified  phone num to add up the current user's contact SET."""
    print("\n == Add a new contact ==")
    phone_num_to_add = input("Enter the phone number to add :").strip()
    
    if my_phone == phone_num_to_add:
        print('⚠️ you can not add your own phone number')
        return
    
    if phone_num_to_add not in wirechat_user:
        print('❌ registration error: this number do not have account on wirechat.')
    # check if the number is already in your contact list
    if  phone_num_to_add in wirechat_user[my_phone]['contacts']:
        print('💬 this number is already in your contact list.')
        return
    # add the friend's phone number to your contact set
    wirechat_user[my_phone]['contacts'].add(phone_num_to_add)
    
    #Also add your number to their contact set so they can chat back
    wirechat_user[phone_num_to_add]['contacts'].add(my_phone)
    friends_name = wirechat_user[phone_num_to_add]['name']
    print(f'✅ Success! {friends_name} has been added to your contact list.')

# == new func: send message
def send_message(my_phone):
    """ Allow the logged-in user to send a message to someone in their contact."""
    print('\n💬 == Send a  message ==')
    my_contacts = list(wirechat_user[my_phone]['contacts'])
    
    if not my_contacts:
        print('your contact list is empty. Add a friend first!')
        return
    
    print('your contacts:')
    
    
