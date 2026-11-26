"use strict";

const API_BASE = window.location.origin;

const form = document.getElementById("loginForm");
const messageBox = document.getElementById("loginMessage");
const loginButton = document.getElementById("loginButton");

document.getElementById("year").textContent = new Date().getFullYear();

function showMessage(message, type) {
    messageBox.textContent = message;
    messageBox.className = `message show ${type}`;
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const phone = document.getElementById("phone").value.trim();
    const password = document.getElementById("password").value;

    if (!phone || !password) {
        showMessage("Enter your phone number and password.", "error");
        return;
    }

    loginButton.disabled = true;
    loginButton.textContent = "Signing in...";

    try {
        const response = await fetch(`${API_BASE}/login`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                phone_num: phone,
                password: password
            })
        });

        const data = await response.json();

        if (!response.ok) {
            showMessage(
                data.detail || "Login failed. Check your details and try again.",
                "error"
            );
            return;
        }

        if (!data.phone) {
            showMessage(
                "Login succeeded, but the server did not return your phone number.",
                "error"
            );
            return;
        }

        if (!data.token) {
            showMessage(
                "Login succeeded, but no session token was returned. Please try again.",
                "error"
            );
            return;
        }

        sessionStorage.setItem("wirechatToken", data.token);
        sessionStorage.setItem("wirechatPhone", data.phone);
        sessionStorage.setItem("wirechatName", data.name || "");

        showMessage("Login successful. Opening your chats...", "success");

        window.location.assign("/chat");
    } catch (error) {
        console.error("Wirechat login error:", error);
        showMessage(
            "Cannot connect to Wirechat. Check that the FastAPI server is running.",
            "error"
        );
    } finally {
        loginButton.disabled = false;
        loginButton.textContent = "Secure Log In";
    }
});
