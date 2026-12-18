package com.clinic.agent.service;

import com.clinic.agent.domain.AppUser;
import com.clinic.agent.dto.Dtos.CreateUserRequest;
import com.clinic.agent.dto.Dtos.LoginRequest;
import com.clinic.agent.dto.Dtos.LoginResponse;
import com.clinic.agent.dto.Dtos.UserDto;
import com.clinic.agent.repo.UserRepository;
import com.clinic.agent.security.JwtService;
import com.clinic.agent.service.Errors.BusinessRuleException;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class UserService {
    private final UserRepository repo;
    private final PasswordEncoder encoder;
    private final JwtService jwt;

    @Transactional(readOnly = true)
    public LoginResponse login(LoginRequest r) {
        AppUser u = repo.findByEmailIgnoreCase(r.email()).orElseThrow(() -> new BadCredentialsException("bad"));
        if (!encoder.matches(r.password(), u.getPasswordHash())) throw new BadCredentialsException("bad");
        return new LoginResponse(jwt.issue(u), jwt.ttl().toSeconds(), UserDto.of(u));
    }

    @Transactional(readOnly = true)
    public UserDto me(String email) {
        return UserDto.of(repo.findByEmailIgnoreCase(email).orElseThrow(() -> new BadCredentialsException("bad")));
    }

    @Transactional(readOnly = true)
    public List<UserDto> list() {
        return repo.findAll().stream().map(UserDto::of).toList();
    }

    @Transactional
    public UserDto create(CreateUserRequest r) {
        if (repo.findByEmailIgnoreCase(r.email()).isPresent()) throw new BusinessRuleException("A user with this email already exists");
        AppUser u = new AppUser();
        u.setEmail(r.email().toLowerCase());
        u.setFullName(r.fullName());
        u.setRole(r.role());
        u.setPasswordHash(encoder.encode(r.password()));
        return UserDto.of(repo.save(u));
    }
}
