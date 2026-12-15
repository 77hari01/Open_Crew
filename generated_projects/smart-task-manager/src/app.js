const tasks = JSON.parse(localStorage.getItem('tasks')) || [];
const taskInput = document.getElementById('taskInput');
const prioritySelect = document.getElementById('prioritySelect');
const taskList = document.getElementById('taskList');
const totalTasks = document.getElementById('totalTasks');
const completedTasks = document.getElementById('completedTasks');
const pendingTasks = document.getElementById('pendingTasks');
const filterAll = document.getElementById('filterAll');
const filterPending = document.getElementById('filterPending');
const filterCompleted = document.getElementById('filterCompleted');
let currentFilter = 'all';

function renderTasks() {
    taskList.innerHTML = '';
    tasks.forEach((task, index) => {
        const li = document.createElement('li');
        li.textContent = task.text;
        const prioritySelect = document.createElement('select');
        prioritySelect.innerHTML = `<option value="low" ${task.priority === 'low' ? 'selected' : ''}>Low</option>
                            <option value="medium" ${task.priority === 'medium' ? 'selected' : ''}>Medium</option>
                            <option value="high" ${task.priority === 'high' ? 'selected' : ''}>High</option>`;
        prioritySelect.onchange = () => editTask(index, prioritySelect.value);
        li.appendChild(prioritySelect);
        const deleteButton = document.createElement('button');
        deleteButton.textContent = 'Delete';
        deleteButton.onclick = () => deleteTask(index);
        li.appendChild(deleteButton);
        const completeButton = document.createElement('button');
        completeButton.textContent = task.completed ? 'Pending' : 'Complete';
        completeButton.onclick = () => toggleComplete(index);
        li.appendChild(completeButton);
        if (currentFilter === 'pending' && task.completed) {
            return;
        }
        if (currentFilter === 'completed' && !task.completed) {
            return;
        }
        taskList.appendChild(li);
    });
    updateStats();
}

function updateStats() {
    totalTasks.textContent = tasks.length;
    completedTasks.textContent = tasks.filter(task => task.completed).length;
    pendingTasks.textContent = tasks.filter(task => !task.completed).length;
}

function addTask() {
    const text = taskInput.value.trim();
    const priority = prioritySelect.value;
    if (text) {
        tasks.push({ text, priority, completed: false });
        saveTasks();
        renderTasks();
        taskInput.value = '';
    }
}

function editTask(index, priority) {
    tasks[index].priority = priority;
    saveTasks();
    renderTasks();
}

function deleteTask(index) {
    tasks.splice(index, 1);
    saveTasks();
    renderTasks();
}

function toggleComplete(index) {
    tasks[index].completed = !tasks[index].completed;
    saveTasks();
    renderTasks();
}

function filterTasks(filter) {
    currentFilter = filter;
    renderTasks();
}

function saveTasks() {
    localStorage.setItem('tasks', JSON.stringify(tasks));
}

renderTasks();