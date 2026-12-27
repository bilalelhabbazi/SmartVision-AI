package com.smartvision.user;

import java.util.Optional;
import java.util.UUID;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;

public interface UserRepository extends JpaRepository<User, UUID> {
    Optional<User> findByEmail(String email);

    boolean existsByEmail(String email);

    /** Recherche dans le nom et l'e-mail. `locate` évite de traiter « % » et « _ » comme des jokers. */
    @Query("""
            select u from User u where :text = '' or locate(lower(:text), lower(u.username)) > 0
                or locate(lower(:text), u.email) > 0 order by u.createdAt desc, u.id""")
    Page<User> search(String text, Pageable page);

    /** Une seule requête : PostgreSQL supprime en cascade tout ce qui est lié. */
    @Modifying
    @Query("delete from User u where u.id = :id")
    void deleteWithData(UUID id);
}
