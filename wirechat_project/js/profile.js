"use strict";

const API_BASE = window.location.origin;
const token = sessionStorage.getItem("wirechatToken");

const form = document.getElementById("profileForm");
const nameInput = document.getElementById("profileDisplayName");
const pictureInput = document.getElementById("pictureInput");
const picture = document.getElementById("profilePicture");
const bioInput = document.getElementById("profileBio");
const bioCount = document.getElementById("bioCount");
const saveButton = document.getElementById("saveProfileButton");
const statusBox = document.getElementById("profileStatus");

function showStatus(message, type) {
    statusBox.textContent = message;
    statusBox.className = `profile-status show ${type}`;
}

function setBioCount() {
    bioCount.textContent = String(bioInput.value.length);
}

function requireLogin() {
    if (!token) {
        window.location.replace("/");
        return false;
    }
    return true;
}

async function loadProfile() {
    if (!requireLogin()) return;

    try {
        const response = await fetch(`${API_BASE}/api/profile/me`, {
            headers: {
                Authorization: `Bearer ${token}`
            }
        });

        const data = await response.json();

        if (response.status === 401) {
            sessionStorage.removeItem("wirechatToken");
            sessionStorage.removeItem("wirechatPhone");
            sessionStorage.removeItem("wirechatName");
            window.location.replace("/");
            return;
        }

        if (!response.ok) {
            throw new Error(data.detail || "Could not load your profile.");
        }

        document.getElementById("profileName").textContent = data.name || "Wirechat User";
        nameInput.value = data.name || "";
        document.getElementById("profilePhone").textContent = data.phone || "";
        document.getElementById("profileEmail").value = data.email || "";
        nameInput.value = data.name || "";
        document.getElementById("profileName").textContent = data.name || "Wirechat User";
        sessionStorage.setItem("wirechatName", data.name || "");
        bioInput.value = data.bio || "";
        setBioCount();

        if (data.profile_picture) {
            picture.src = `${data.profile_picture}?t=${Date.now()}`;
        }

    } catch (error) {
        showStatus(error.message || "Could not load your profile.", "error");
    }
}

pictureInput.addEventListener("change", () => {
    const file = pictureInput.files && pictureInput.files[0];
    if (!file) return;

    const allowedTypes = ["image/jpeg", "image/png", "image/webp"];

    if (!allowedTypes.includes(file.type)) {
        pictureInput.value = "";
        showStatus("Choose a JPEG, PNG, or WebP image.", "error");
        return;
    }

    if (file.size > 3 * 1024 * 1024) {
        pictureInput.value = "";
        showStatus("Your image must be 3 MB or smaller.", "error");
        return;
    }

    picture.src = URL.createObjectURL(file);
});

bioInput.addEventListener("input", setBioCount);

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    if (!requireLogin()) return;

    const formData = new FormData();
    formData.append("name", nameInput.value.trim());
    formData.append("bio", bioInput.value);

    const file = pictureInput.files && pictureInput.files[0];
    if (file) {
        formData.append("picture", file);
    }

    saveButton.disabled = true;
    saveButton.textContent = "Saving...";

    try {
        const response = await fetch(`${API_BASE}/api/profile/me`, {
            method: "PUT",
            headers: {
                Authorization: `Bearer ${token}`
            },
            body: formData
        });

        const data = await response.json();

        if (response.status === 401) {
            sessionStorage.removeItem("wirechatToken");
            sessionStorage.removeItem("wirechatPhone");
            sessionStorage.removeItem("wirechatName");
            window.location.replace("/");
            return;
        }

        if (!response.ok) {
            throw new Error(data.detail || "Could not save your profile.");
        }

        bioInput.value = data.bio || "";
        setBioCount();

        if (data.profile_picture) {
            picture.src = `${data.profile_picture}?t=${Date.now()}`;
        }

        pictureInput.value = "";
        showStatus("Your profile has been updated successfully.", "success");

    } catch (error) {
        showStatus(error.message || "Could not save your profile.", "error");
    } finally {
        saveButton.disabled = false;
        saveButton.textContent = "Save Changes";
    }
});

loadProfile();
