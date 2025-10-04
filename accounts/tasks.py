from django.conf import settings
from django.core.mail import EmailMessage, EmailMultiAlternatives
from django.core.cache import cache
from django.template.loader import render_to_string
from django.contrib.gis.geoip2 import GeoIP2

from celery import shared_task
import logging
import json
import os

logger = logging.getLogger(__name__)

################### GeoLite2-City Location Detection ##################### 

def _detect_location_by_ip_core(ip_address):
    """
    Core logic for IP location detection that can be called synchronously or asynchronously.
    """
    # Skip location detection for localhost/local IPs
    if ip_address in ['127.0.0.1', '::1', 'localhost'] or ip_address.startswith('192.168.') or ip_address.startswith('10.'):
        logger.info(f"Skipping location detection for local IP: {ip_address}")
        return None
    
    # Cache key for this IP
    cache_key = f"location_{ip_address}"
    cached_location = cache.get(cache_key)
    if cached_location:
        logger.info(f"Returning cached location for IP: {ip_address}")
        return cached_location
    
    try:
        # Use Django's built-in GeoIP2
        g = GeoIP2()
        
        # Get city data (includes country, region, etc.)
        city_data = g.city(ip_address)
        country_data = g.country(ip_address)
        
        location = {
            "ip_address": ip_address,
            "continent": city_data.get('continent_name'),
            "country": city_data.get('country_name'),
            "country_short": city_data.get('country_code'),
            "state": city_data.get('region'),
            "city": city_data.get('city'),
            "zipcode": city_data.get('postal_code'),
            "latitude": city_data.get('latitude'),
            "longitude": city_data.get('longitude'),
            "timezone": city_data.get('time_zone'),
        }
        
        # Cache the result for 24 hours (86400 seconds)
        cache.set(cache_key, location, 86400)
        logger.info(f"Location detected for IP {ip_address}: {location.get('city')}, {location.get('country')}")
        
        return location
        
    except Exception as e:
        logger.error(f"Error detecting location for IP {ip_address}: {str(e)}")
        return None

@shared_task
def detect_location_by_ip(ip_address):
    """
    Celery task wrapper for IP location detection.
    Returns location data or None if detection fails.
    """
    return _detect_location_by_ip_core(ip_address)


################### Alternative: Simple API-based Location Detection ##################### 
@shared_task
def detect_location_by_ip_api(ip_address):
    """
    Alternative: Detect location using free IP geolocation API.
    Simpler but requires internet connection and has rate limits.
    """
    import requests
    
    # Cache key for this IP
    cache_key = f"location_api_{ip_address}"
    cached_location = cache.get(cache_key)
    if cached_location:
        return cached_location
    
    try:
        # Using ipapi.co (free tier: 1000 requests/day)
        response = requests.get(f'https://ipapi.co/{ip_address}/json/', timeout=10)
        data = response.json()
        
        if response.status_code == 200 and data.get('error') != True:
            location = {
                "ip_address": ip_address,
                "continent": data.get('continent_code'),
                "country": data.get('country_name'),
                "country_short": data.get('country_code'),
                "state": data.get('region'),
                "city": data.get('city'),
                "zipcode": data.get('postal'),
                "latitude": data.get('latitude'),
                "longitude": data.get('longitude'),
                "timezone": data.get('timezone'),
            }
            
            # Cache for 24 hours
            cache.set(cache_key, location, 86400)
            logger.info(f"Location detected via API for IP {ip_address}: {location.get('city')}, {location.get('country')}")
            return location
        else:
            logger.warning(f"API error for IP {ip_address}: {data.get('reason', 'Unknown error')}")
            return None
            
    except Exception as e:
        logger.error(f"Error detecting location via API for IP {ip_address}: {str(e)}")
        return None
        
    