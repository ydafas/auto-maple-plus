"""Login, 2nd-password and revive automation driven by on-screen templates."""

import random
import time

import cv2
import pyautogui
import pyotp

import src.common.config as config
import src.common.utils as utils
from src.common import templates
from src.gui.automation.main import AutomationParams

REVIVE_TEMPLATE = templates.load('revive.png')
MAPLE_ID_FIELD = templates.load('mapleIDField.png')
PASSWORD_FIELD = templates.load('passwordField.png')

# Older settings stored the world by name (modern GMS worlds). Kept for compatibility.
LEGACY_WORLD_PRESSES = {
    "aquila": 4,
    "bootes": 3,
    "cassiopeia": 2,
    "delphinus": 1
}

# Channels to pick from at random, and how many channels each row of the picker shows
CHANNEL_COUNT = 20
CHANNELS_PER_ROW = 5


def world_down_presses(setting):
    """Converts the World setting into the number of down-arrow presses in the world list."""

    setting = str(setting).strip().lower()
    if setting in LEGACY_WORLD_PRESSES:
        return LEGACY_WORLD_PRESSES[setting]
    try:
        return max(0, int(setting))
    except ValueError:
        print(f"[!] World setting '{setting}' is not a number; using the first world")
        return 0


def channel_moves(channel, per_row=CHANNELS_PER_ROW):
    """Returns (down, right) arrow presses to reach 1-based CHANNEL from the top-left one."""

    index = channel - 1
    return index // per_row, index % per_row


def autoRevive():
    frame = config.capture.frame #entire screen
    matches = utils.multi_match(frame, REVIVE_TEMPLATE, 0.8)
    if not matches:
        return
    okButtonPos = matches[0]
    pyautogui.click(x=okButtonPos[0]+config.capture.window["left"],y=okButtonPos[1]+config.capture.window["top"])
    pyautogui.move(0,50)

def autoLogin():
    time.sleep(0.5) #slow it down abit because it is 2fast2scary
    try:
        frame = config.capture.frame #entire screen
        username = AutomationParams('Automation Settings').get("auto_login_username")
        password = AutomationParams('Automation Settings').get("auto_login_pw1")
        secretKey = AutomationParams('Automation Settings').get("auto_2FA_secretkey")
        world = AutomationParams('Automation Settings').get("auto_world")
        if not username or not password:
            print("[!] Auto-login skipped: username or password is not set")
            return

        #input username
        usernamePos = utils.multi_match(frame, MAPLE_ID_FIELD, threshold=0.8)
        if usernamePos != []:
            pyautogui.click(x=int(usernamePos[0][0])+int(config.capture.window["left"]),y=int(usernamePos[0][1])+int(config.capture.window["top"]))
            pyautogui.write(username)
        
        #input password
        passwordPos = utils.multi_match(frame, PASSWORD_FIELD, threshold=0.8)
        if passwordPos != []:
            pyautogui.click(x=int(passwordPos[0][0])+int(config.capture.window["left"]),y=int(passwordPos[0][1])+int(config.capture.window["top"]))
            pyautogui.write(password)
            time.sleep(0.5)
            pyautogui.press("enter")
            time.sleep(0.5)

            #input OTP (only if a 2FA secret key is set)
            if secretKey:
                totp = pyotp.TOTP(secretKey)
                pyautogui.write(totp.now())
                time.sleep(0.5)
                pyautogui.press("enter")
            time.sleep(2)

            #choose world
            pyautogui.press("down", presses=world_down_presses(world))
            time.sleep(0.5)
            pyautogui.press("enter")
            #choose channel
            downMoves, rightMoves = channel_moves(random.randint(1, CHANNEL_COUNT))
            pyautogui.press("down",presses=downMoves)
            pyautogui.press("right",presses=rightMoves)
            pyautogui.press("enter")
            time.sleep(2)
            pyautogui.press("enter")
    except Exception as e:
        print(e)

def auto2ndPW():
    frame = config.capture.frame #entire screen
    secondPassword = AutomationParams('Automation Settings').get("auto_2ndPW_pw2")
    clickOffset = 5
    xoffset = config.capture.window["left"]
    yoffset = config.capture.window["top"]

    if not secondPassword:
        print("[!] Auto 2nd password skipped: 2nd password is not set")
        return
    shiftPos = cv2.imread("assets/onscreenKB/shift.png",0)

    for char in secondPassword:
        if char.isupper():
            charofInterest = cv2.imread("assets/onscreenKB/"+"{}.png".format(char.lower()),0)
            #find location
            charPos = utils.multi_match(frame,charofInterest,threshold=0.9)
            #shift
            shiftPos = utils.multi_match(frame,shiftPos, threshold=0.9)
            pyautogui.click(x=shiftPos[0][0]+xoffset,y=shiftPos[0][1]+yoffset)
            #click key
            pyautogui.click(x=(charPos[0][0]+clickOffset+xoffset),y=(charPos[0][1]+clickOffset+yoffset))
            #unshift
            pyautogui.click(x=shiftPos[0][0]+xoffset,y=shiftPos[0][1]+yoffset)
        else: 
            #input
            charofInterest = cv2.imread("assets/onscreenKB/"+"{}.png".format(char),0)
            charPos = utils.multi_match(frame,charofInterest, threshold=0.9)
            pyautogui.click(x=(charPos[0][0]+clickOffset+xoffset),y=(charPos[0][1]+clickOffset+yoffset))

    pyautogui.press("enter")