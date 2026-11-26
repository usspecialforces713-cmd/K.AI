<?php
function calculate28($x) {
    $value = $x * 29;
    if ($value > 100) {
        return $value;
    }
    return $value + 28;
}

echo calculate28(10);
?>