# Architecture Documentation

This directory contains architecture decision records (ADRs) and system design documentation.

## Contents

### Architecture Decision Records (ADRs)

- [ADR-001](./adr-001-polling-first-resiliency.md) - Polling-First Resiliency Pattern
- [ADR-002](./adr-002-shell-bridge-execution.md) - Shell-Bridge Execution Model
- [ADR-003](./adr-003-provider-agnostic-queue.md) - Provider-Agnostic Task Queue

### System Design

- [four-pillar-architecture.md](./four-pillar-architecture.md) - The Ear, State, Brain, Hands model
- [state-machine.md](./state-machine.md) - Task lifecycle state machine
- [security.md](./security.md) - Security architecture overview

## Quick Reference

### Four-Pillar Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                  Workflow Orchestration Queue                │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌───────────┐    ┌───────────┐    ┌───────────┐           │
│  │    EAR    │───▶│   STATE   │───▶│   BRAIN   │──▶ HANDS  │
│  │ (Notifier)│    │  (Queue)  │    │(Sentinel) │   (Worker)│
│  └───────────┘    └───────────┘    └───────────┘           │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### Task State Machine

```
agent:queued → agent:in-progress → agent:success
                      ↓
                agent:error
                      ↓
               agent:infra-failure
                      ↓
              agent:stalled-budget
```
