def determine_limits(user_obj):
    user_group = user_obj.get_group_name() 
    
    # Check the dialogue and character limits based on the user group
    if user_group == 'free':
        token_limit = 100
        dialogue_limit = 10
    elif user_group == 'basic':
        token_limit = 500
        dialogue_limit = 30
    elif user_group == 'pro':
        token_limit = 500
        dialogue_limit = 30
    elif user_group == 'enterprise':
        token_limit = 2000
        dialogue_limit = 2000
    elif user_group == 'support':
        token_limit = 10000
        dialogue_limit = 10000
    elif user_group == 'admin':
        token_limit = 10000
        dialogue_limit = 10000
    else:
        token_limit = 0
        dialogue_limit = 0
    return token_limit, dialogue_limit

def limit_characters(string, limit):
    if len(string) <= limit:
        return string  # Return the original string if it's within the limit
    else:
        return string[:limit] + '...'  # Slice the string and append '...' if it exceeds the limit
    