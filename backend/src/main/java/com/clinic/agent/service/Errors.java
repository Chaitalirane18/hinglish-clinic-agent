package com.clinic.agent.service;

public final class Errors {
    private Errors() {}

    /** 404 */
    public static class NotFoundException extends RuntimeException {
        public NotFoundException(String m) { super(m); }
    }

    /** 422: request is well-formed but violates a business rule. */
    public static class BusinessRuleException extends RuntimeException {
        public BusinessRuleException(String m) { super(m); }
    }

    /** 409: slot taken (DB exclusion constraint or live Redis hold). */
    public static class SlotConflictException extends RuntimeException {
        public SlotConflictException(String m) { super(m); }
        public SlotConflictException(String m, Throwable cause) { super(m, cause); }
    }
}
