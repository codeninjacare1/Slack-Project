from django import template
from django.utils.safestring import mark_safe
import re

register = template.Library()

@register.filter(name='highlight_mentions')
def highlight_mentions(value):
    if not value:
        return ""
    
    # Regex to find @username
    # \b ensures we match word boundaries (though @ starts a word usually)
    # We look for @ followed by alphanumeric/underscores
    pattern = r'@(\w+)'
    
    def replace(match):
        username = match.group(1)
        return f'<span class="mention">@{username}</span>'
    
    # Use regex sub to replace matches with the span
    result = re.sub(pattern, replace, value)
    return mark_safe(result)
@register.filter
def get_item(dictionary, key):
    if dictionary is None:
        return None
    return dictionary.get(key)
