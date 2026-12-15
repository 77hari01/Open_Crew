// Initialize tasks from localStorage
let tasks = JSON.parse(localStorage.getItem('tasks')) || [];
let currentFilter = 'all';

// Function to render tasks
function renderTasks() {
    const taskList = document.getElementById('taskList');
    taskList.innerHTML = '';
    tasks.forEach((task, index) => {
        const li = document.createElement('li');
        li.innerHTML = `
            <span class="task-text" contenteditable="true" data-index="${index}">${task.text}</span>
            <select class="task-priority" data-index="${index}">
                <option value="low" ${task.priority === 'low' ? 'selected' : ''}>Low</option>
                <option value="medium" ${task.priority === 'medium' ? 'selected' : ''}>Medium</option>
                <option value="high" ${task.priority === 'high' ? 'selected' : ''}>High</option>
            </select>
            <button onclick="deleteTask(${index})">Delete</button>
            <input type="checkbox" class="task-checkbox" ${task.completed ? 'checked' : ''} data-index="${index}">
        `;
        if (task.completed) {
            li.classList.add('completed');
        }
        taskList.appendChild(li);
    });
}

// Function to add a new task
function addTask() {
    const taskInput = document.getElementById('taskInput');
    const prioritySelect = document.getElementById('prioritySelect');
    const text = taskInput.value.trim();
    const priority = prioritySelect.value;
    if (text) {
        tasks.push({ text, priority, completed: false });
        saveTasks();
        renderTasks();
        taskInput.value = '';
    }
}

// Function to edit a task
function editTask(index) {
    const taskText = document.querySelector(`li[data-index="${index}"] .task-text`);
    const newText = taskText.innerText.trim();
    if (newText) {
        tasks[index].text = newText;
        saveTasks();
        renderTasks();
    }
}

// Function to delete a task
function deleteTask(index) {
    tasks.splice(index, 1);
    saveTasks();
    renderTasks();
}

// Function to filter tasks
function filterTasks(filter) {
    currentFilter = filter;
    renderTasks();
}

// Function to update statistics
function updateStats() {
    const totalTasksElement = document.getElementById('totalTasks');
    const completedTasksElement = document.getElementById('completedTasks');
    const pendingTasksElement = document.getElementById('pendingTasks');
    const totalTasks = tasks.length;
    const completedTasks = tasks.filter(task => task.completed).length;
    const pendingTasks = totalTasks - completedTasks;
    totalTasksElement.innerText = totalTasks;
    completedTasksElement.innerText = completedTasks;
    pendingTasksElement.innerText = pendingTasks;
}

// Function to save tasks to localStorage
function saveTasks() {
    localStorage.setItem('tasks', JSON.stringify(tasks));
}

// Event listeners for task text and checkbox changes
document.addEventListener('DOMContentLoaded', () => {
    renderTasks();
    updateStats();
    document.getElementById('taskList').addEventListener('input', (e) => {
        if (e.target.classList.contains('task-text')) {
            editTask(e.target.getAttribute('data-index'));
        }
    });
    document.getElementById('taskList').addEventListener('change', (e) => {
        if (e.target.classList.contains('task-checkbox')) {
            const index = e.target.getAttribute('data-index');
            tasks[index].completed = e.target.checked;
            saveTasks();
            renderTasks();
            updateStats();
        } else if (e.target.classList.contains('task-priority')) {
            const index = e.target.getAttribute('data-index');
            tasks[index].priority = e.target.value;
            saveTasks();
        }
    });
});
