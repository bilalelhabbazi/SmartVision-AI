package com.smartvision.user;

import com.smartvision.common.ApiException;
import com.smartvision.media.MediaFileRepository;
import com.smartvision.media.MediaStorage;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class UserService {
    private final UserRepository users;
    private final PreferencesRepository preferences;
    private final MediaFileRepository media;
    private final MediaStorage storage;
    private final TransactionTemplate tx;

    UserService(UserRepository users, PreferencesRepository preferences, MediaFileRepository media,
                MediaStorage storage, TransactionTemplate tx) {
        this.users = users;
        this.preferences = preferences;
        this.media = media;
        this.storage = storage;
        this.tx = tx;
    }

    public UserDto get(UUID id) {
        return UserDto.of(find(id));
    }

    public UserDto rename(UUID id, String username) {
        User user = find(id);
        if (username != null) {
            user.setUsername(username.strip());
            user = users.save(user);
        }
        return UserDto.of(user);
    }

    /** Efface le compte et toutes ses données, puis les fichiers une fois la base à jour. */
    public void delete(UUID id) {
        var paths = tx.execute(s -> {
            var found = media.findPathsByUser(id);
            users.deleteWithData(id);
            return found;
        });
        paths.forEach(storage::delete);
    }

    public PreferencesDto preferences(UUID id) {
        return preferences.findById(id).map(UserPreferences::toDto).orElse(PreferencesDto.DEFAULT);
    }

    public PreferencesDto savePreferences(UUID id, PreferencesDto dto) {
        return preferences.save(new UserPreferences(id, dto)).toDto();
    }

    private User find(UUID id) {
        return users.findById(id).orElseThrow(() ->
                new ApiException(401, "UNAUTHORIZED", "Votre session a expiré. Connectez-vous à nouveau."));
    }
}
