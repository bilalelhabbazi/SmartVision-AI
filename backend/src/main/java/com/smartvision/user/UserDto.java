package com.smartvision.user;

import java.util.UUID;

public record UserDto(UUID id, String username, String email, Role role) {
    public static UserDto of(User u) {
        return new UserDto(u.getId(), u.getUsername(), u.getEmail(), u.getRole());
    }
}
