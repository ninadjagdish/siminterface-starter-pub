# Third-Party Notices

This project uses third-party open-source components. The packages below are
direct dependencies used by this repository through `backend/requirements.txt`,
root `package.json`, or `frontend/package.json`.

These packages are not vendored in this repository. If you distribute a
packaged application, installer, container, or environment that includes these
packages, include the applicable upstream license notices with that
distribution.

## Runtime Python Packages

### PySD

Project: PySD
Repository: [https://github.com/SDXorg/pysd](https://github.com/SDXorg/pysd)
License: MIT License
Use in this project: imports and runs supported XMILE and Vensim MDL System
Dynamics models through the local backend.
Upstream license: [https://github.com/SDXorg/pysd/blob/master/LICENSE](https://github.com/SDXorg/pysd/blob/master/LICENSE)

### FastAPI

Project: FastAPI
Repository: [https://github.com/fastapi/fastapi](https://github.com/fastapi/fastapi)
License: MIT License
Use in this project: local backend API framework.
Upstream license: [https://github.com/fastapi/fastapi/blob/master/LICENSE](https://github.com/fastapi/fastapi/blob/master/LICENSE)

### Uvicorn

Project: Uvicorn
Repository: [https://github.com/Kludex/uvicorn](https://github.com/Kludex/uvicorn)
License: BSD 3-Clause License
Use in this project: local ASGI development server for the FastAPI backend.
Upstream license: [https://github.com/Kludex/uvicorn/blob/main/LICENSE.md](https://github.com/Kludex/uvicorn/blob/main/LICENSE.md)

### python-multipart

Project: python-multipart
Repository: [https://github.com/Kludex/python-multipart](https://github.com/Kludex/python-multipart)
License: Apache License 2.0
Use in this project: multipart form parsing for model and attachment uploads.
Upstream license: [https://github.com/Kludex/python-multipart/blob/main/LICENSE.txt](https://github.com/Kludex/python-multipart/blob/main/LICENSE.txt)

### python-dotenv

Project: python-dotenv
Repository: [https://github.com/theskumar/python-dotenv](https://github.com/theskumar/python-dotenv)
License: BSD 3-Clause License
Use in this project: loads local `.env` configuration for the backend.
Upstream license: [https://github.com/theskumar/python-dotenv/blob/main/LICENSE](https://github.com/theskumar/python-dotenv/blob/main/LICENSE)

### Pydantic

Project: Pydantic
Repository: [https://github.com/pydantic/pydantic](https://github.com/pydantic/pydantic)
License: MIT License
Use in this project: backend request, response, configuration, and tool schema
validation.
Upstream license: [https://github.com/pydantic/pydantic/blob/main/LICENSE](https://github.com/pydantic/pydantic/blob/main/LICENSE)

### OpenAI Python SDK

Project: OpenAI Python SDK
Repository: [https://github.com/openai/openai-python](https://github.com/openai/openai-python)
License: Apache License 2.0
Use in this project: OpenAI Responses API integration for the local AI
assistant.
Upstream license: [https://github.com/openai/openai-python/blob/main/LICENSE](https://github.com/openai/openai-python/blob/main/LICENSE)

### pandas

Project: pandas
Repository: [https://github.com/pandas-dev/pandas](https://github.com/pandas-dev/pandas)
License: BSD 3-Clause License
Use in this project: tabular simulation output handling.
Upstream license: [https://github.com/pandas-dev/pandas/blob/main/LICENSE](https://github.com/pandas-dev/pandas/blob/main/LICENSE)

### matplotlib

Project: Matplotlib
Repository: [https://github.com/matplotlib/matplotlib](https://github.com/matplotlib/matplotlib)
License: Matplotlib License
Use in this project: installed as a backend Python dependency for PySD-adjacent
plotting and compatibility needs.
Upstream license: [https://github.com/matplotlib/matplotlib/blob/main/LICENSE/LICENSE](https://github.com/matplotlib/matplotlib/blob/main/LICENSE/LICENSE)

## Runtime Frontend Packages

### React

Project: React
Repository: [https://github.com/facebook/react](https://github.com/facebook/react)
License: MIT License
Use in this project: frontend UI framework.
Upstream license: [https://github.com/facebook/react/blob/main/LICENSE](https://github.com/facebook/react/blob/main/LICENSE)

### React DOM

Project: React DOM
Repository: [https://github.com/facebook/react](https://github.com/facebook/react)
License: MIT License
Use in this project: renders the React frontend into the browser DOM.
Upstream license: [https://github.com/facebook/react/blob/main/LICENSE](https://github.com/facebook/react/blob/main/LICENSE)

### Recharts

Project: Recharts
Repository: [https://github.com/recharts/recharts](https://github.com/recharts/recharts)
License: MIT License
Use in this project: frontend charts for simulation outputs and comparisons.
Upstream license: [https://github.com/recharts/recharts/blob/main/LICENSE](https://github.com/recharts/recharts/blob/main/LICENSE)

## Frontend Icon Assets

### Lucide Icons

Project: Lucide Icons
Repository: [https://github.com/lucide-icons/lucide](https://github.com/lucide-icons/lucide)
License: ISC License, with MIT License terms for Feather-derived icons listed
in the upstream Lucide license.
Use in this project: downloaded SVG interface icons in `frontend/public/icons/`.
Upstream license: [https://github.com/lucide-icons/lucide/blob/main/LICENSE](https://github.com/lucide-icons/lucide/blob/main/LICENSE)

## Development and Test Tooling

### Vite

Project: Vite
Repository: [https://github.com/vitejs/vite](https://github.com/vitejs/vite)
License: MIT License
Use in this project: frontend development server and build tooling.
Upstream license: [https://github.com/vitejs/vite/blob/main/LICENSE](https://github.com/vitejs/vite/blob/main/LICENSE)

### Vite React Plugin

Project: @vitejs/plugin-react
Repository: [https://github.com/vitejs/vite-plugin-react](https://github.com/vitejs/vite-plugin-react)
License: MIT License
Use in this project: React support for Vite.
Upstream license: [https://github.com/vitejs/vite-plugin-react/blob/main/LICENSE](https://github.com/vitejs/vite-plugin-react/blob/main/LICENSE)

### TypeScript

Project: TypeScript
Repository: [https://github.com/microsoft/TypeScript](https://github.com/microsoft/TypeScript)
License: Apache License 2.0
Use in this project: frontend type checking.
Upstream license: [https://github.com/microsoft/TypeScript/blob/main/LICENSE.txt](https://github.com/microsoft/TypeScript/blob/main/LICENSE.txt)

### concurrently

Project: concurrently
Repository: [https://github.com/open-cli-tools/concurrently](https://github.com/open-cli-tools/concurrently)
License: MIT License
Use in this project: starts the backend and frontend development servers with
one `npm run dev` command.
Upstream license: [https://github.com/open-cli-tools/concurrently/blob/main/LICENSE](https://github.com/open-cli-tools/concurrently/blob/main/LICENSE)

### pytest

Project: pytest
Repository: [https://github.com/pytest-dev/pytest](https://github.com/pytest-dev/pytest)
License: MIT License
Use in this project: backend test runner.
Upstream license: [https://github.com/pytest-dev/pytest/blob/main/LICENSE](https://github.com/pytest-dev/pytest/blob/main/LICENSE)

### HTTPX

Project: HTTPX
Repository: [https://github.com/encode/httpx](https://github.com/encode/httpx)
License: BSD 3-Clause License
Use in this project: backend test client dependency used with FastAPI testing.
Upstream license: [https://github.com/encode/httpx/blob/master/LICENSE.md](https://github.com/encode/httpx/blob/master/LICENSE.md)

### Vitest

Project: Vitest
Repository: [https://github.com/vitest-dev/vitest](https://github.com/vitest-dev/vitest)
License: MIT License
Use in this project: frontend test runner.
Upstream license: [https://github.com/vitest-dev/vitest/blob/main/LICENSE](https://github.com/vitest-dev/vitest/blob/main/LICENSE)

### Testing Library React

Project: Testing Library React
Repository: [https://github.com/testing-library/react-testing-library](https://github.com/testing-library/react-testing-library)
License: MIT License
Use in this project: frontend React component testing.
Upstream license: [https://github.com/testing-library/react-testing-library/blob/main/LICENSE](https://github.com/testing-library/react-testing-library/blob/main/LICENSE)

### Testing Library jest-dom

Project: Testing Library jest-dom
Repository: [https://github.com/testing-library/jest-dom](https://github.com/testing-library/jest-dom)
License: MIT License
Use in this project: frontend DOM assertions for tests.
Upstream license: [https://github.com/testing-library/jest-dom/blob/main/LICENSE](https://github.com/testing-library/jest-dom/blob/main/LICENSE)

### DefinitelyTyped Type Packages

Project: DefinitelyTyped
Packages: `@types/node`, `@types/react`, `@types/react-dom`
Repository: [https://github.com/DefinitelyTyped/DefinitelyTyped](https://github.com/DefinitelyTyped/DefinitelyTyped)
License: MIT License
Use in this project: TypeScript type definitions for Node.js, React, and React
DOM during frontend development and type checking.
Upstream license: [https://github.com/DefinitelyTyped/DefinitelyTyped/blob/master/LICENSE](https://github.com/DefinitelyTyped/DefinitelyTyped/blob/master/LICENSE)

### jsdom

Project: jsdom
Repository: [https://github.com/jsdom/jsdom](https://github.com/jsdom/jsdom)
License: MIT License
Use in this project: browser-like DOM environment for frontend tests.
Upstream license: [https://github.com/jsdom/jsdom/blob/main/LICENSE.txt](https://github.com/jsdom/jsdom/blob/main/LICENSE.txt)

## MIT License Text

The MIT License grants broad permission to use, copy, modify, merge, publish,
distribute, sublicense, and sell copies of the software, provided that the
copyright notice and permission notice are included in copies or substantial
portions.

The software is provided as-is, without warranty.

## ISC License Text

The ISC License grants permission to use, copy, modify, and distribute the
software for any purpose, with or without fee, provided that the copyright notice
and permission notice appear in all copies.

The software is provided as-is, without warranty.

See each upstream project for the full applicable license text.
