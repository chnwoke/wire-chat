"use strict";

const API_BASE = window.location.origin;

const form = document.getElementById("resetPasswordForm");
const emailInput = document.getElementById("email");
const codeInput = document.getElementById("code");
const passwordInput = document.getElementById("newPassword");
const confirmInput = document.getElementById("confirmPassword");
const messageBox = document.getElementById("resetPasswordMessage");
const submitButton = document.getElementById("resetPasswordButton");

document.getElementById("year").textContent = new Date().getFullYear();

const urlEmail = new URLSearchParams(window.location.search).get("email");
const savedEmail = sessionStorage.getItem("wirechatResetEmail");

emailInput.value = (urlEmail || savedEmail || "").trim().toLowerCase();

function showMessage(message, type) {
    messageBox.textContent = message;
    messageBox.className = `message show ${type}`;
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const email = emailInput.value.trim().toLowerCase();
    const code = codeInput.value.trim();
    const newPassword = passwordInput.value;
    const confirmPassword = confirmInput.value;

    if (!/^\d{6}$/.test(code)) {
        showMessage("Enter the six-digit reset code.", "error");
        return;
    }

    if (newPassword.length < 8) {
        showMessage(
            "Your new password must contain at least 8 characters.",
            "error"
        );
        return;
    }

    if (newPassword !== confirmPassword) {
        showMessage("Your passwords do not match.", "error");
        return;
    }

    submitButton.disabled = true;
    submitButton.textContent = "Resetting...";

    try {
        const response = await fetch(`${API_BASE}/reset-password`, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                email,
                code,
                new_password: newPassword
            })
        });

        let data = {};
        try {
            data = await response.json();
        } catch {
            data = {};
        }

        if (!response.ok) {
            showMessage(data.detail || "Could not reset your password.", "error");
            return;
        }

        sessionStorage.removeItem("wirechatResetEmail");
        showMessage(
            data.message || "Password reset successfully. You can now log in.",
            "success"
        );

        window.setTimeout(() => {
            window.location.assign("/");
        }, 1800);
    } catch (error) {
        console.error("Reset-password error:", error);
        showMessage(
            "Cannot connect to Wirechat. Check that the server is running.",
            "error"
        );
    } finally {
        submitButton.disabled = false;
        submitButton.textContent = "Reset Password";
    }
});
