"use strict";

const API_BASE = window.location.origin;

const form = document.getElementById("verifyEmailForm");
const emailInput = document.getElementById("email");
const codeInput = document.getElementById("code");
const messageBox = document.getElementById("verifyEmailMessage");
const verifyButton = document.getElementById("verifyEmailButton");
const resendButton = document.getElementById("resendCodeButton");

document.getElementById("year").textContent = new Date().getFullYear();

const urlEmail = new URLSearchParams(window.location.search).get("email");
const savedEmail = sessionStorage.getItem("wirechatVerificationEmail");

emailInput.value = (urlEmail || savedEmail || "").trim().toLowerCase();

function showMessage(message, type) {
    messageBox.textContent = message;
    messageBox.className = `message show ${type}`;
}

async function readResponse(response) {
    try {
        return await response.json();
    } catch {
        return {};
    }
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const email = emailInput.value.trim().toLowerCase();
    const code = codeInput.value.trim();

    if (!email || !/^\d{6}$/.test(code)) {
        showMessage("Enter your email and the six-digit code.", "error");
        return;
    }

    verifyButton.disabled = true;
    verifyButton.textContent = "Verifying...";

    try {
        const response = await fetch(`${API_BASE}/verify-email`, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({email, code})
        });

        const data = await readResponse(response);

        if (!response.ok) {
            showMessage(data.detail || "Email verification failed.", "error");
            return;
        }

        sessionStorage.removeItem("wirechatVerificationEmail");
        showMessage(
            data.message || "Email verified successfully. You can now log in.",
            "success"
        );

        window.setTimeout(() => {
            window.location.assign("/");
        }, 1800);
    } catch (error) {
        console.error("Email verification error:", error);
        showMessage(
            "Cannot connect to Wirechat. Check that the server is running.",
            "error"
        );
    } finally {
        verifyButton.disabled = false;
        verifyButton.textContent = "Verify Email";
    }
});

resendButton.addEventListener("click", async () => {
    const email = emailInput.value.trim().toLowerCase();

    if (!email) {
        showMessage("Enter your email address first.", "error");
        emailInput.focus();
        return;
    }

    resendButton.disabled = true;
    resendButton.textContent = "Sending...";

    try {
        const response = await fetch(`${API_BASE}/resend-verification`, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({email})
        });

        const data = await readResponse(response);

        if (!response.ok) {
            showMessage(data.detail || "Could not resend the code.", "error");
            return;
        }

        showMessage(
            data.message || "A new verification code has been sent.",
            "success"
        );
    } catch (error) {
        console.error("Resend verification error:", error);
        showMessage(
            "Cannot connect to Wirechat. Check that the server is running.",
            "error"
        );
    } finally {
        resendButton.disabled = false;
        resendButton.textContent = "Resend Verification Code";
    }
});
