#!/usr/bin/env python3
"""Quick test to show the prompt functionality"""
import sys
import os

# Simulate the prompt function
def test_prompt():
    print("\n" + "="*80)
    print("🤖 SYSTEM BRIEF CONFIGURATION")
    print("="*80)
    print("\n📋 Current System Brief (from .env):")
    print("-" * 80)
    print("You are an Security based AI research assistant...")
    print("-" * 80)
    
    print("\n❓ Would you like to set a custom system brief for this session?")
    print("   [y] Yes, set custom brief")
    print("   [n] No, use .env brief (default)")
    
    response = input("\nYour choice [y/n]: ").strip().lower()
    
    if response in ['y', 'yes']:
        print("\n✏️  Enter your custom system brief (press Enter when done):")
        print("-" * 80)
        custom_brief = input("> ").strip()
        
        if custom_brief:
            print("-" * 80)
            print("\n✅ Custom system brief set!")
            print(f"   {custom_brief}")
        else:
            print("\n⚠️  Empty input, using .env system brief")
    else:
        print("\n✅ Using system brief from .env")
    
    print("="*80 + "\n")

if __name__ == "__main__":
    test_prompt()
