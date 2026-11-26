"use strict";

const API_BASE = window.location.origin;

const form = document.getElementById("registerForm");
const messageBox = document.getElementById("registerMessage");
const registerButton = document.getElementById("registerButton");

document.getElementById("year").textContent = new Date().getFullYear();

function showMessage(message, type) {
    messageBox.textContent = message;
    messageBox.className = `message show ${type}`;
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const name = document.getElementById("name").value.trim();
    const phone = document.getElementById("phone").value.trim();
    const email = document.getElementById("email").value.trim().toLowerCase();
    const password = document.getElementById("password").value;
    const confirmPassword = document.getElementById("confirmPassword").value;

    if (!name || !phone || !email || !password || !confirmPassword) {
        showMessage("Please complete all fields.", "error");
        return;
    }

    if (password.length < 8) {
        showMessage("Your password must contain at least 8 characters.", "error");
        return;
    }

    if (password !== confirmPassword) {
        showMessage("Your passwords do not match.", "error");
        return;
    }

    registerButton.disabled = true;
    registerButton.textContent = "Creating account...";

    try {
        const response = await fetch(`${API_BASE}/register`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                name: name,
                phone_num: phone,
                email: email,
                password: password,
                confirm_password: confirmPassword
            })
        });

        const data = await response.json();

        if (!response.ok) {
            showMessage(data.detail || "Registration failed.", "error");
            return;
        }

        sessionStorage.setItem("wirechatVerificationEmail", email);

        window.location.assign(
            `/verify-email?email=${encodeURIComponent(email)}`
        );
    } catch (error) {
        console.error("Registration error:", error);
        showMessage(
            "Cannot connect to Wirechat. Check that the server is running.",
            "error"
        );
    } finally {
        registerButton.disabled = false;
        registerButton.textContent = "Create Account";
    }
});
