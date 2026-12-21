package com.smartvision.user;

import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;

public interface UserRepository extends JpaRepository<User, UUID> {
    Optional<User> findByEmail(String email);

    boolean existsByEmail(String email);

    /** Une seule requête : PostgreSQL supprime en cascade tout ce qui est lié. */
    @Modifying
    @Query("delete from User u where u.id = :id")
    void deleteWithData(UUID id);
}
