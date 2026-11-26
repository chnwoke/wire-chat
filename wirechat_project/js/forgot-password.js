"use strict";

const API_BASE = window.location.origin;

const form = document.getElementById("forgotPasswordForm");
const emailInput = document.getElementById("email");
const messageBox = document.getElementById("forgotPasswordMessage");
const submitButton = document.getElementById("forgotPasswordButton");

document.getElementById("year").textContent = new Date().getFullYear();

function showMessage(message, type) {
    messageBox.textContent = message;
    messageBox.className = `message show ${type}`;
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const email = emailInput.value.trim().toLowerCase();

    if (!email) {
        showMessage("Enter your email address.", "error");
        return;
    }

    submitButton.disabled = true;
    submitButton.textContent = "Sending...";

    try {
        const response = await fetch(`${API_BASE}/forgot-password`, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({email})
        });

        let data = {};
        try {
            data = await response.json();
        } catch {
            data = {};
        }

        if (!response.ok) {
            showMessage(
                data.detail || "Could not request a reset code.",
                "error"
            );
            return;
        }

        sessionStorage.setItem("wirechatResetEmail", email);

        showMessage(
            data.message || "If a verified account exists, a reset code will be sent.",
            "success"
        );

        window.setTimeout(() => {
            window.location.assign(
                `/reset-password?email=${encodeURIComponent(email)}`
            );
        }, 1800);
    } catch (error) {
        console.error("Forgot-password error:", error);
        showMessage(
            "Cannot connect to Wirechat. Check that the server is running.",
            "error"
        );
    } finally {
        submitButton.disabled = false;
        submitButton.textContent = "Send Reset Code";
    }
});
